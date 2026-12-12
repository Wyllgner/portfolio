import threading
from http.client import HTTPConnection
from pathlib import Path

from builder.serve import server


def test_root_redirects_and_paths_outside_the_base_are_404(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<!doctype html><title>oi</title>")
    httpd = server(tmp_path, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        status = {}
        for path in ("/", "/portfolio", "/portfolio/", "/robots.txt", "/favicon.ico"):
            connection = HTTPConnection("127.0.0.1", httpd.server_address[1])
            connection.request("GET", path)
            response = connection.getresponse()
            status[path] = (response.status, response.getheader("Location"))
            connection.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert status == {
        "/": (302, "/portfolio/"),
        "/portfolio": (302, "/portfolio/"),
        "/portfolio/": (200, None),
        "/robots.txt": (404, None),
        "/favicon.ico": (404, None),
    }


def test_missing_page_inside_the_base_gets_the_404_page(tmp_path: Path) -> None:
    (tmp_path / "404.html").write_text("<!doctype html><title>não achei</title>")
    httpd = server(tmp_path, 0, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        replies = {}
        for path in ("/portfolio/nada/", "/fora/"):
            connection = HTTPConnection("127.0.0.1", httpd.server_address[1])
            connection.request("GET", path)
            response = connection.getresponse()
            replies[path] = (response.status, "não achei" in response.read().decode())
            connection.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert replies == {"/portfolio/nada/": (404, True), "/fora/": (404, False)}
