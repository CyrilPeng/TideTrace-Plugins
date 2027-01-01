from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .contract import INDEX_LIMIT, encode, read_index, require, verify_artifact
from .files import check_path, read_file, write_new
from .registry import SITE, Registry

PAGES = ('index.html', 'market.css', 'market.mjs', 'contract.mjs', 'guide.html', 'license.txt')
TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.txt': 'text/plain; charset=utf-8',
}


def contents(registry: Registry) -> dict[str, bytes]:
    registry.audit_sources()
    files = {name: read_file(SITE / name, INDEX_LIMIT) for name in PAGES}
    files.update(registry.artifact_files())
    files['index.json'] = encode(registry.snapshot())
    return files


def build(registry: Registry, destination: Path) -> dict:
    files = contents(registry)
    check_path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    for name, raw in files.items():
        write_new(destination / name, raw)
    registry.verify_site(destination)
    return {'directory': str(destination), 'files': len(files), 'revision': len(registry.events)}


def server(site: Path, port: int) -> ThreadingHTTPServer:
    static = {name: read_file(site / name, INDEX_LIMIT) for name in (*PAGES, 'index.json')}
    for entry in read_index(static['index.json'])['plugins']:
        if entry['status'] == 'approved':
            name = entry['artifact']
            raw = read_file(site / name)
            verify_artifact(entry, raw)
            static[name] = raw

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_HEAD(self):
            self.respond(send_body=False)

        def do_GET(self):
            self.respond(send_body=True)

        def respond(self, *, send_body: bool):
            host = self.headers.get('Host')
            expected = {f'{address}:{self.server.server_port}' for address in ('127.0.0.1', 'localhost')}
            if host not in expected:
                self.send_error(403)
                return
            try:
                path = urlsplit(self.path).path
            except ValueError:
                self.send_error(400)
                return
            name = 'index.html' if path == '/' else path.removeprefix('/')
            if name not in static:
                self.send_error(404)
                return
            raw = static[name]
            self.send_response(200)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Content-Type', TYPES[Path(name).suffix])
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            if send_body:
                self.wfile.write(raw)

    require(0 <= port <= 65535, 'PORT', 'port', '端口须在 0–65535 之间')
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)
