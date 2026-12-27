"""View the contact sheets at http://localhost:8017/ (some browsers restrict pages opened straight from disk)."""
import functools
import http.server
import os

Handler = http.server.SimpleHTTPRequestHandler
Handler.extensions_map = {**Handler.extensions_map, '.xhtml': 'application/xhtml+xml', '.svg': 'image/svg+xml', '.js': 'text/javascript'}
repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
print('http://localhost:8017/  (Ctrl-C to stop)', flush=True)
http.server.ThreadingHTTPServer(('127.0.0.1', 8017), functools.partial(Handler, directory=repo)).serve_forever()
