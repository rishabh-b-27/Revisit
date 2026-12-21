"""Playwright checks on an isolated database. Optional product tour captures."""

import os, sys, tempfile, threading, secrets
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from zipfile import ZipFile


def check(out: Path | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(REVISIT_DATA=tmp, REVISIT_HOST="", REVISIT_OFFLINE="1")
        from server import app, create_server, settings, call_command

        call_command("migrate", interactive=False, verbosity=0)
        server = create_server(app, host="127.0.0.1", port=0)
        settings.PUBLIC_HOST = f"127.0.0.1:{server.effective_port}"
        import vault.views as views

        url = views.origin = "http://" + settings.PUBLIC_HOST
        stop = threading.Event()

        def serve() -> None:
            while not stop.is_set():
                server.asyncore.loop(timeout=0.1, map=server._map, count=1)

        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        p = sync_playwright().start()
        b = p.chromium.launch(channel="chrome" if sys.platform == "darwin" else None)
        page = b.new_page(viewport={"width": 1280, "height": 840})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "/demo/")

        def capture(i: int, y: int = 0) -> None:
            if out:
                page.evaluate("(n)=>window.scrollTo(0,n)", y)
                page.screenshot(path=str(out / f"{i}.png"))

        def button(name: str):
            return page.get_by_role("button", name=name, exact=True)

        for i, label in enumerate(["Parked", "Monitor", "Revisit"]):
            page.locator(".buttons button").nth(i).click()
            expect(page.locator("#status")).to_contain_text(label)
            capture(i)
        for i, label in enumerate(["Debt model", "Sensitivities", "Deal note"]):
            button(label).click()
            capture(i + 3, 450)
            if not i:
                capture(6, 1100)
        with page.expect_download() as dl:
            page.locator("#excel").click()
        assert ZipFile(dl.value.path()).testzip() is None
        page.set_viewport_size({"width": 360, "height": 768})
        assert page.evaluate("document.documentElement.scrollWidth<=360")
        page.goto(url)
        button("Create account").click()
        password = secrets.token_urlsafe(24)
        for k, v in [
            ("Username", "test.user"),
            ("Password", password),
            ("Confirm password", password),
        ]:
            page.get_by_label(k, exact=True).fill(v)
        button("Create account").click()
        button("I’ve saved it").click()
        page.get_by_label("Ask the archive").fill("Who needed a leadership handover?")
        button("Search notes").click()
        expect(page.locator("#archive p")).to_contain_text("Project Vertex")
        expect(page.locator("#archive summary").first).to_contain_text("sentence 1")
        page.get_by_role("tab", name="Sensitivity").click()
        assert page.locator(".heat td").count() == 50
        with page.expect_download() as dl:
            button("Download Excel").click()
        assert ZipFile(dl.value.path()).testzip() is None
        button("Edit deal").click()
        page.get_by_label("Buyer", exact=True).fill("Audit & Co")
        button("Save and screen").click()
        expect(page.locator("#detail")).to_contain_text("Audit & Co")
        assert not errors, errors
        b.close()
        p.stop()
        stop.set()
        worker.join(timeout=5)
        assert not worker.is_alive(), "Test server failed to stop"
        server.task_dispatcher.shutdown()
        server.asyncore.close_all(server._map)
        print("Playwright checks passed")


if __name__ == "__main__":
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
