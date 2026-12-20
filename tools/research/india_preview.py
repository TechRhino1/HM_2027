"""Loopback-only research preview while the supervised dashboard runs its previous build."""
import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from jarvis.markets.india_lab import dashboard, start

STATIC = Path(__file__).resolve().parents[2]/".scratch"/"india-standalone"
PORT = 8512
API = "/api/markets/india-lab"


class Reader(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == API:
            body = json.dumps(dashboard(),allow_nan=False).encode()
            mime = "application/json"
        elif path in ("/","/static/app/","/static/app/index.html"):
            body = (STATIC/"india.html").read_bytes()
            mime = "text/html"
        elif path.startswith("/static/app/assets/"):
            target = (STATIC/path[len("/static/app/"):]).resolve()
            if target.parent!=STATIC/"assets" or not target.is_file() or target.suffix not in (".js",".css",".woff2",".svg"):
                return self.send_error(404)
            mime = "application/javascript" if target.suffix==".js" else mimetypes.guess_type(target.name)[0]
            body = target.read_bytes()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    if not (STATIC/"india.html").is_file():
        raise SystemExit("Run npm run build:india in frontend first")
    stop=threading.Event()
    with ThreadingHTTPServer(("127.0.0.1",PORT),Reader) as server:
        server.timeout=1
        start(stop)
        import time
        check=0
        try:
            while True:
                server.handle_request()
                if time.monotonic()<check:
                    continue
                check=time.monotonic()+15
                try:
                    with urlopen("http://127.0.0.1:8501"+API,timeout=2) as resp:
                        if "prov" in json.load(resp):
                            break
                except (OSError,ValueError):
                    pass
        finally:
            stop.set()


if __name__=="__main__":
    main()
