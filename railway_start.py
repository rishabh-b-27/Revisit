"""Run only behind Railway's HTTPS edge, with a dedicated persistent volume."""

import os
from pathlib import Path


def main():
    domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN", "")
    volume = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH", "")
    if not domain or volume != "/data" or not Path(volume).is_dir():
        raise SystemExit("Generate a Railway domain and attach a volume at /data.")
    if len(os.getenv("REVISIT_INVITE", "")) < 32:
        raise SystemExit("Configure the REVISIT_INVITE secret before deploying.")
    os.environ.update(REVISIT_HOST=domain, REVISIT_DATA="/data/revisit")
    if os.getuid() == 0:
        folder = Path("/data/revisit")
        folder.mkdir(mode=0o700, exist_ok=True)
        os.chown(folder, 10001, 10001)
        os.setgroups([])
        os.setgid(10001)
        os.setuid(10001)
    from server import app, call_command, create_server

    call_command("migrate", interactive=False, verbosity=0)
    call_command("clearsessions")

    def edge(environ, respond):
        if (
            environ.get("PATH_INFO") == "/healthz"
            and environ["REQUEST_METHOD"] == "GET"
        ):
            respond(
                "200 OK",
                [("Content-Type", "text/plain"), ("Cache-Control", "no-store")],
            )
            return [b"ok"]
        return app(environ, respond)

    instance = create_server(
        edge,
        host="0.0.0.0",
        port=int(os.environ["PORT"]),
        url_scheme="https",
        threads=6,
        max_request_body_size=2500000,
        channel_timeout=60,
        clear_untrusted_proxy_headers=True,
    )
    instance.run()


if __name__ == "__main__":
    main()
