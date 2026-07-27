"""Servidor HTTP local que captura o redirect do OAuth2 do Strava (localhost:8080/callback)."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

_SUCCESS_HTML = b"<html><body><h1>Autorizado! Pode fechar esta aba.</h1></body></html>"


class OAuthCallbackServer:
    def __init__(self, port: int = 8080) -> None:
        self._port = port
        self._code: str | None = None
        self._state: str | None = None
        self._error: str | None = None
        self._received = threading.Event()

    def wait_for_callback(self, timeout: float = 300) -> tuple[str, str]:
        httpd = HTTPServer(("localhost", self._port), self._build_handler())
        thread = threading.Thread(target=httpd.handle_request, daemon=True)
        thread.start()

        received_in_time = self._received.wait(timeout)
        thread.join(timeout=1)
        httpd.server_close()

        if not received_in_time:
            raise TimeoutError("Autorização não concluída a tempo.")
        if self._error or not self._code or not self._state:
            raise RuntimeError(f"Autorização falhou: {self._error or 'código ausente'}")

        return self._code, self._state

    def _build_handler(self) -> type[BaseHTTPRequestHandler]:
        server = self

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                query = parse_qs(urlparse(self.path).query)
                server._code = query.get("code", [None])[0]
                server._state = query.get("state", [None])[0]
                server._error = query.get("error", [None])[0]

                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(_SUCCESS_HTML)
                server._received.set()

            def log_message(self, format: str, *args: object) -> None:
                return

        return CallbackHandler
