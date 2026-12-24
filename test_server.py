from http.server import HTTPServer, BaseHTTPRequestHandler
import sys

class TestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{"test": "ok"}')

server = HTTPServer(('0.0.0.0', 8001), TestHandler)
print('[Test] Server running on http://0.0.0.0:8001')
sys.stdout.flush()
try:
    server.serve_forever()
except Exception as e:
    print(f'Server error: {e}')
    import traceback
    traceback.print_exc()
    sys.exit(1)