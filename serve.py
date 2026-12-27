"""Local server for the site: python3 serve.py [--port N] [--no-open]

Used instead of `python -m http.server` because it sets JavaScript's file type itself
(Windows can get it wrong, which stops the page loading), adds security headers, never
lists folders, and only answers this computer.
"""
import argparse, functools, http.server, os, socketserver, threading, urllib.parse, webbrowser

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {"": "application/octet-stream", ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
                      ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", ".bin": "application/octet-stream"}

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        if any(c in urllib.parse.unquote(self.path.split("?")[0]) for c in "\\:\0"):   # these mean something special in Windows paths
            return self.send_error(404)
        try:
            return super().send_head()
        except (ValueError, OSError):          # for example a null byte in the address
            self.send_error(404)

    def list_directory(self, path):
        self.send_error(404)

    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    request_queue_size = 128                   # the default of 5 drops connections in a burst
    allow_reuse_address = os.name != "nt"      # on Windows this would let two servers share a port

    def handle_error(self, request, address):  # a browser closing early is not an error
        pass


def make_server(port=0):
    return Server(("127.0.0.1", port), functools.partial(Handler, directory=SITE))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=2027)
    a.add_argument("--no-open", action="store_true")
    a = a.parse_args()
    for port in list(range(a.port, a.port + 20)) + [0]:
        try:
            server = make_server(port)
            break
        except OSError:
            continue
    url = f"http://localhost:{server.server_address[1]}"
    print(f"Season Twenty is running at {url}\nClose this window to stop it.")
    if not a.no_open:
        threading.Timer(0.6, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
