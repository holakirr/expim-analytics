from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import sys
import ledger

DB = ledger.ROOT / 'demo.sqlite'
FILES = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
         '/style.css': ('style.css', 'text/css')}


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, status=200, mime='application/json'):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def serve(self):
        host = f'127.0.0.1:{self.server.server_port}'
        if self.headers.get('Host') != host:
            return self.reply({'error': 'Откройте адрес из терминала'}, 403)
        url = urlsplit(self.path)
        if self.command == 'GET' and url.path in FILES:
            file, mime = FILES[url.path]
            return self.reply((ledger.ROOT / file).read_bytes(), mime=mime)
        if url.path != '/api':
            return self.reply({}, 404)
        try:
            with closing(ledger.connect(DB)) as db:
                if self.command == 'POST':
                    if (self.headers.get('Origin') != 'http://' + host or
                            self.headers.get_content_type() != 'application/json'):
                        return self.reply({}, 403)
                    size = int(self.headers.get('Content-Length', '0'))
                    if not 0 < size <= 4096:
                        return self.reply({}, 413)
                    ledger.add(db, json.loads(self.rfile.read(size)))
                    return self.reply({'saved': True}, 201)
                q = parse_qs(url.query)
                self.reply(ledger.report(db, q.get('start', [''])[0], q.get('end', [''])[0]))
        except (ValueError, RecursionError) as error:
            self.reply({'error': str(error)}, 400)
        except ledger.sqlite3.Error:
            self.reply({'error': 'Ошибка базы данных. Проверьте доступ к файлу.'}, 500)

    do_GET = do_POST = serve


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    with HTTPServer(('127.0.0.1', port), Handler) as server:
        with closing(ledger.connect(DB)) as connection:
            ledger.initialize(connection)
        print(f'http://127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()
