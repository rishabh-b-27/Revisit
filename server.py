import os, sys, webbrowser

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
from django.core.wsgi import get_wsgi_application
from django.core.management import call_command, execute_from_command_line
from django.conf import settings
from waitress import create_server

app = get_wsgi_application()
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "--open":
        execute_from_command_line(sys.argv)
    else:
        call_command("migrate", interactive=False, verbosity=0)
        call_command("clearsessions")
        proxy = (
            {
                "trusted_proxy": "127.0.0.1",
                "trusted_proxy_headers": {"x-forwarded-proto"},
            }
            if settings.HOST
            else {}
        )
        server = create_server(
            app,
            **proxy,
            host="127.0.0.1",
            port=8731,
            threads=6,
            max_request_body_size=2500000,
            channel_timeout=60,
        )
        if "--open" in sys.argv:
            webbrowser.open("http://127.0.0.1:8731/")
        server.run()
