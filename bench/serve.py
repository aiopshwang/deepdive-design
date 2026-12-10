#!/usr/bin/env python3
"""Serve the deepdive-design test bench: the gallery host on PORT and the live sites on PORT+1, on 127.0.0.1 only.

    python3 bench/serve.py <built dir> [--port 8765] [--log FILE]

Tests use start(out_dir, port=0, log=None), which picks two free ports, builds the bench for them and returns
(gallery url, live url, stop). Standard library only. Python 3.9+.
"""
import argparse
import functools
import os
import signal
import socket
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".md": "text/markdown; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
         ".txt": "text/plain; charset=utf-8", ".png": "image/png"}


class Handler(SimpleHTTPRequestHandler):
    host_name = "gallery"
    log_path = None
    lock = threading.Lock()

    def guess_type(self, path):
        return TYPES.get(os.path.splitext(path)[1].lower()) or SimpleHTTPRequestHandler.guess_type(self, path)

    def log_message(self, fmt, *args):
        pass

    def log_request(self, code="-", size="-"):
        if self.log_path:
            with self.lock, open(self.log_path, "a", encoding="utf-8") as f:
                f.write("%s %s %s %s\n" % (self.host_name, self.command, self.path, code))


def _server(root, port, name, log):
    handler = type("H_" + name, (Handler,), {"host_name": name, "log_path": log})
    return ThreadingHTTPServer(("127.0.0.1", port), functools.partial(handler, directory=root))


def free_port():
    while True:
        with socket.socket() as a:
            a.bind(("127.0.0.1", 0))
            port = a.getsockname()[1]
        try:
            with socket.socket() as b:
                b.bind(("127.0.0.1", port + 1))
            return port
        except OSError:
            continue


def start(out_dir, port=0, log=None):
    """Build (when port is 0, for two fresh ports) and serve in background threads. Returns (gallery, live, stop)."""
    if not port:
        port = free_port()
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import make_site
        make_site.build(out_dir, port)
    servers = [_server(os.path.join(out_dir, "gallery-host"), port, "gallery", log), _server(os.path.join(out_dir, "live-host"), port + 1, "live", log)]
    for s in servers:
        threading.Thread(target=s.serve_forever, daemon=True).start()

    def stop():
        for s in servers:
            s.shutdown()
            s.server_close()

    return "http://127.0.0.1:%d" % port, "http://127.0.0.1:%d" % (port + 1), stop


def main(argv=None):
    parser = argparse.ArgumentParser(description="Serve the deepdive-design test bench on 127.0.0.1.")
    parser.add_argument("out_dir")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log")
    args = parser.parse_args(argv)
    gallery, live, stop = start(args.out_dir, args.port, args.log)
    print("gallery %s/web/ · decks %s/decks/ · live %s/" % (gallery, gallery, live), flush=True)
    done = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *a: done.set())
    done.wait()
    stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
