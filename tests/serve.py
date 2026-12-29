"""Serves the example shop as http://northbeam.example to anything that uses this address as its http_proxy."""
import http.server
import os
import urllib.parse

SHOP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop")


class Shop(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=SHOP, **k)

    def translate_path(self, path):
        return super().translate_path(urllib.parse.urlsplit(path).path or "/")

    def log_message(self, *a):
        pass


def start(handler=Shop, port=0):
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)


if __name__ == "__main__":
    s = start(port=8799)
    print("http_proxy=http://127.0.0.1:8799")
    s.serve_forever()
