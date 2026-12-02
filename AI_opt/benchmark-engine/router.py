import http.server
import socketserver
import threading
import urllib.request
import urllib.error
import itertools

class ReplicaRouter:
    def __init__(self, replica_urls: list[str], port: int = 9000):
        self.replica_urls = replica_urls
        self.port = port
        self.url_cycle = itertools.cycle(replica_urls)
        self.httpd = None
        self.server_thread = None

    def start(self) -> None:
        url_cycle = self.url_cycle
        
        class ProxyHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self._proxy()

            def do_POST(self):
                self._proxy()

            def _proxy(self):
                target_base = next(url_cycle)
                target_url = f"{target_base.rstrip('/')}{self.path}"
                
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length) if content_length > 0 else None
                
                headers = {k: v for k, v in self.headers.items() if k.lower() != "host"}
                
                req = urllib.request.Request(target_url, data=body, headers=headers, method=self.command)
                try:
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        self.send_response(resp.status)
                        for k, v in resp.headers.items():
                            self.send_header(k, v)
                        self.end_headers()
                        self.wfile.write(resp.read())
                except urllib.error.HTTPError as e:
                    self.send_response(e.code)
                    for k, v in e.headers.items():
                        self.send_header(k, v)
                    self.end_headers()
                    self.wfile.write(e.read())
                except Exception as e:
                    self.send_response(502)
                    self.end_headers()
                    self.wfile.write(f"Proxy error: {str(e)}".encode("utf-8"))

            def log_message(self, format, *args):
                pass # suppress router logs

        class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True

        self.httpd = ThreadedHTTPServer(("0.0.0.0", self.port), ProxyHandler)
        self.server_thread = threading.Thread(target=self.httpd.serve_forever)
        self.server_thread.daemon = True
        self.server_thread.start()

    def stop(self) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None
