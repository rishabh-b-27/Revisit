from __future__ import annotations
from typing import Any, Callable
from django.http import HttpRequest
import os, json, re, secrets, subprocess, threading, time
from django.conf import settings
from django.contrib import auth
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.urls import path
from django.utils.crypto import salted_hmac
from .models import Vault, Window, Event
from .finance import validate, screen, require, scenario
from .imports import parse_csv
import csv
from .market import market_for
from .finance import DEFAULTS, sensitivity
from .extraction import extract_note
from .excel import export_model

base = settings.BASE
origin = ("https://" if settings.HOST else "http://") + settings.PUBLIC_HOST
worker = threading.BoundedSemaphore(1)


def error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def boundary(next_handler: Callable) -> Callable:
    def handle(req: HttpRequest) -> HttpResponse:
        if req.get_host() != settings.PUBLIC_HOST or (
            req.method != "GET" and req.headers.get("Origin") != origin
        ):
            return error("Request denied.", 403)
        response = next_handler(req)
        response["Cache-Control"] = "no-store"
        response["Content-Security-Policy"] = (
            "default-src 'none'; connect-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        )
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["Cross-Origin-Resource-Policy"] = "same-origin"
        return response

    return handle


def asset(name: str, mime: str) -> Callable:
    def serve(req: HttpRequest) -> HttpResponse:
        return HttpResponse(
            (base / name).read_bytes(), content_type=mime + "; charset=utf-8"
        )

    return serve


def digest(s: str) -> str:
    return salted_hmac("revisit", s, algorithm="sha256").hexdigest()


@transaction.atomic
def limited(key: str, limit: int, seconds: int = 600) -> bool:
    now = int(time.time())
    Window.objects.filter(start__lt=now - 3600).delete()
    w, _ = Window.objects.get_or_create(bucket=key, defaults={"start": now})
    if now - w.start >= seconds:
        w.start, w.count = now, 0
    w.count += 1
    w.save()
    return w.count > limit


def record(user: User, action: str) -> None:
    Event.objects.create(owner=user, action=action)


def seal(spaces: dict) -> bytes:
    return settings.CIPHER.encrypt(json.dumps(spaces).encode())


def welcome(req: HttpRequest, code: str | None = None) -> JsonResponse:
    return JsonResponse(
        {
            "remaining": max(
                0, int(req.session.get("deadline", time.time()) - time.time())
            ),
            "invite": bool(settings.HOST),
            "csrf": get_token(req),
            "user": req.user.username if req.user.is_authenticated else None,
            "code": code,
        }
    )


def password_error(p: str, u: User) -> JsonResponse | None:
    if not isinstance(p, str) or len(p) > 128:
        return error("Use 15 to 128 characters.")
    try:
        validate_password(p, u)
    except ValidationError as ex:
        return error(" ".join(ex.messages))


def signin(req: HttpRequest, op: str, data: dict) -> JsonResponse:
    username = data["username"].strip().lower()
    require(re.fullmatch("[a-z0-9_.-]{3,40}", username))
    password = data["password"]
    require(isinstance(password, str) and len(password) <= 128)
    if limited("auth", 60) or limited("auth:" + digest(username), 10):
        return error("Too many attempts. Try again in 10 minutes.", 429)
    code = None
    if op == "register":
        if settings.HOST and not secrets.compare_digest(
            data.get("invite", "").encode(), os.environ["REVISIT_INVITE"].encode()
        ):
            return error("Valid invitation required.", 400)
        user = User(username=username)
        issue = password_error(password, user)
        if issue:
            return issue
        code = secrets.token_urlsafe(24)
        user.set_password(password)
        spaces = {
            "demo": {"rows": json.loads((base / "sample.json").read_text()), "bps": 0},
            "private": {"rows": [], "bps": 0},
        }
        try:
            with transaction.atomic():
                user.save()
                Vault.objects.create(
                    owner=user, payload=seal(spaces), recovery=digest(code)
                )
        except IntegrityError:
            return error("Unable to create account. Choose another username.")
    elif op == "recover":
        token = data["token"].strip()
        require(0 < len(token) < 100)
        with transaction.atomic():
            v = Vault.objects.filter(
                owner__username=username, recovery=digest(token)
            ).first()
            if not v:
                return error("Invalid username or recovery code.", 401)
            user = v.owner
            issue = password_error(password, user)
            if issue:
                return issue
            code = secrets.token_urlsafe(24)
            user.set_password(password)
            user.save()
            v.recovery = digest(code)
            v.save(update_fields=["recovery"])
    else:
        user = auth.authenticate(req, username=username, password=password)
        if not user:
            return error("Invalid username or password.", 401)
    req.session.flush()
    auth.login(req, user)
    req.session["deadline"] = time.time() + settings.SESSION_COOKIE_AGE
    record(
        user,
        {
            "register": "Account created",
            "login": "Signed in",
            "recover": "Password reset",
        }[op],
    )
    return welcome(req, code)


def checkpoint(v: Vault, mode: str, space: dict) -> str:
    return digest(f"{v.owner_id}:{mode}:{space.get('version', 0)}")


def workspace(req: HttpRequest, op: str, data: dict) -> HttpResponse:
    mode = data["mode"]
    require(mode in ["demo", "private"])
    if op == "save":
        updated = validate(data["space"])
        if len(json.dumps(updated, ensure_ascii=False).encode()) > 2_300_000:
            return error(
                "Workspace exceeds 2.3 MB. Shorten notes or remove deals.", 413
            )
        with transaction.atomic():
            v = Vault.objects.get(owner=req.user)
            spaces = json.loads(settings.CIPHER.decrypt(v.payload))
            if data["revision"] != checkpoint(v, mode, spaces[mode]):
                return error(
                    "Another tab changed this workspace. Your edit has not been saved.",
                    409,
                )
            updated["version"] = spaces[mode].get("version", 0) + 1
            spaces[mode] = updated
            v.payload = seal(spaces)
            v.revision += 1
            v.save(update_fields=["payload", "revision"])
            record(req.user, "Updated " + mode + " workspace")
    else:
        v = Vault.objects.get(owner=req.user)
        spaces = json.loads(settings.CIPHER.decrypt(v.payload))
    current = spaces[mode]
    revision = checkpoint(v, mode, current)
    rows = [{**DEFAULTS, **d} for d in current["rows"]]
    market = market_for(rows)
    points = market["points"]
    bench = points[0]["value"] if points else None
    if op in ("preview", "import", "excel"):
        if data["revision"] != revision:
            return error("This workspace has changed. Reload before previewing.", 409)
        if op == "excel":
            d = next((x for x in rows if x["id"] == data["id"]), None)
            if not d:
                return error("Deal not found.", 404)
            score = screen(d, current["bps"], benchmark=bench)
            if data.get("rate") != score["rate"]:
                return error("The rate changed. Refresh the workspace first.", 409)
            response = HttpResponse(
                export_model(d, score),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = 'attachment; filename="Revisit-LBO.xlsx"'
            return response
        if op == "preview":
            return JsonResponse(scenario(current, data["bps"], benchmark=bench))
        try:
            rows = parse_csv(data["text"], current["rows"])
        except (ValueError, csv.Error) as ex:
            return error(str(ex))
        ready = [
            d
            for d in rows
            if screen(d, current["bps"], full=False)["status"] == "Revisit"
        ]
        return JsonResponse(
            dict(
                rows=rows,
                ready=len(ready),
                fees=sum(d["ev"] * d["fee"] / 100 for d in ready),
            )
        )
    space = {"rows": rows, "bps": current["bps"], "market": market, "scores": {}}
    for d in rows:
        score = screen(d, space["bps"], benchmark=bench)
        score["tables"] = sensitivity(d, score["rate"])
        if d["spread"] >= 0 and points:
            prior = screen(d, space["bps"], full=False, benchmark=points[1]["value"])
            score["prior"] = dict(
                rate=prior["rate"], irr=prior["now"], status=prior["status"]
            )
            score["crossed"] = (
                prior["status"] != "Revisit" and score["status"] == "Revisit"
            )
        space["scores"][d["id"]] = score
    return JsonResponse({"space": space, "revision": revision})


def review(req: HttpRequest, data: dict) -> JsonResponse:

    note = data["note"]
    require(isinstance(note, str) and 0 < len(note) <= 4500)
    if limited("review:" + str(req.user.pk), 12, 60) or not worker.acquire(False):
        return error("Model busy. Try again shortly.", 429)
    try:
        a = extract_note(note, use_model=not bool(settings.HOST))
        if a["evidence"] not in note:
            a["evidence"] = ""
        record(req.user, "Reviewed note")
        return JsonResponse(a)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError):
        return error("On-device review unavailable.", 503)
    finally:
        worker.release()


def api(req: HttpRequest, op: str) -> HttpResponse:
    if req.user.is_authenticated and req.session.get("deadline", 0) <= time.time():
        auth.logout(req)
    if op == "session" and req.method == "GET":
        return welcome(req)
    if req.method != "POST" or req.content_type != "application/json":
        return error("JSON POST required.", 405)
    try:
        data = json.loads(req.body)
        require(isinstance(data, dict))
        if op in ["register", "login", "recover"]:
            return signin(req, op, data)
        if not req.user.is_authenticated:
            return error("Sign in again.", 401)
        if op == "logout":
            record(req.user, "Signed out")
            auth.logout(req)
            return welcome(req)
        if op == "password":
            if limited("password:" + str(req.user.pk), 8):
                return error("Try again later.", 429)
            if not req.user.check_password(data["current"]):
                return error("Incorrect current password.")
            issue = password_error(data["password"], req.user)
            if issue:
                return issue
            code = secrets.token_urlsafe(24)
            with transaction.atomic():
                req.user.set_password(data["password"])
                req.user.save()
                Vault.objects.filter(owner=req.user).update(recovery=digest(code))
                record(req.user, "Changed password")
            auth.update_session_auth_hash(req, req.user)
            req.session["deadline"] = time.time() + settings.SESSION_COOKIE_AGE
            return welcome(req, code)
        if op == "events":
            return JsonResponse(
                {
                    "events": list(
                        Event.objects.filter(owner=req.user)
                        .order_by("-pk")
                        .values("at", "action")[:10]
                    )
                }
            )
        if op in ["load", "save", "preview", "import", "excel"]:
            return workspace(req, op, data)
        if op == "review":
            return review(req, data)
        return error("Unknown action.", 404)
    except Vault.DoesNotExist:
        return error("This account has no workspace. Contact the administrator.", 409)
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        return error("Invalid input. Check the fields and try again.")


def frontend(name: str) -> Any:
    return path(name, asset(name, "text/javascript"))


urlpatterns = [
    *[
        frontend(name)
        for name in (
            "analysis.js",
            "editor.js",
            "scenarios.js",
            "model.js",
            "session.js",
        )
    ],
    path("", asset("index.html", "text/html")),
    path("style.css", asset("style.css", "text/css")),
    path("archive.js", asset("hosted/assets/archive.js", "text/javascript")),
    path("app.js", asset("app.js", "text/javascript")),
    path("account.js", asset("account.js", "text/javascript")),
    path("api/<str:op>", api),
]

for filename in (
    "",
    "demo.css",
    "style.css",
    "demo.js",
    "model.js",
    "cases.js",
    "Meridian-0.xlsx",
    "Meridian-1.xlsx",
    "Meridian-2.xlsx",
):
    kind = {
        "css": "text/css",
        "js": "text/javascript",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }.get(filename.split(".")[-1], "text/html")
    urlpatterns.append(
        path("demo/" + filename, asset("demo/" + (filename or "index.html"), kind))
    )
