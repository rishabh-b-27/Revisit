import os, secrets, tempfile

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        os.environ.update(
            REVISIT_DATA=t,
            REVISIT_HOST="pilot.example.org",
            REVISIT_INVITE=secrets.token_urlsafe(40),
        )
        import server
        from django.test import Client
        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        c = Client(
            enforce_csrf_checks=True,
            HTTP_HOST="pilot.example.org",
            HTTP_ORIGIN="https://pilot.example.org",
            HTTP_X_FORWARDED_PROTO="https",
        )
        tok = c.get("/api/session").json()["csrf"]
        data = dict(username="example", password=secrets.token_urlsafe(32))

        def signup():
            return c.post(
                "/api/register",
                data,
                content_type="application/json",
                HTTP_X_CSRFTOKEN=tok,
            )

        assert signup().status_code == 400
        data["invite"] = os.environ["REVISIT_INVITE"]
        res = signup()
        assert res.status_code == 200 and res.cookies["__Host-rv_session"]["secure"]
        assert res.cookies["__Host-rv_session"]["httponly"]
        assert res.headers["Strict-Transport-Security"] == "max-age=3600"
        print("Hosted invitation and cookie tests passed")
