
import os
import json
import hmac
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from coordination import (
    open_db, ingest, register, acquire,
    finish, search, status
)

MAX_BODY = 1024 * 1024

class Handler(BaseHTTPRequestHandler):

    def reply(self, code, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        expected = "Bearer " + self.server.token
        actual = self.headers.get("Authorization", "")
        return hmac.compare_digest(
            actual.encode(), expected.encode()
        )

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {
                "service": "Mnemora",
                "status": "online",
                "version": "4.0"
            })

        if not self.authorized():
            return self.reply(401, {"error": "Unauthorized"})

        if self.path == "/status":
            db = open_db()
            try:
                return self.reply(200, status(db))
            finally:
                db.close()

        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.authorized():
            return self.reply(401, {"error": "Unauthorized"})

        db = None

        try:
            length = int(self.headers.get("Content-Length", "0"))

            if not 0 < length <= MAX_BODY:
                return self.reply(413, {"error": "Invalid body size"})

            d = json.loads(self.rfile.read(length))

            if not isinstance(d, dict):
                raise ValueError("JSON object required")

            db = open_db()

            if self.path == "/contribute":
                result = {
                    "id": ingest(db, d),
                    "status": "pending"
                }

            elif self.path == "/search":
                result = search(
                    db, d["domain"], d["query"],
                    public_only=True
                )

            elif self.path == "/agent/register":
                result = register(
                    db, d["agent"], d["capabilities"]
                )

            elif self.path == "/task/acquire":
                result = acquire(
                    db, d["agent"], d.get("seconds", 300)
                )

            elif self.path == "/task/finish":
                result = finish(
                    db, d["agent"], d["task"],
                    d["token"], d["result"],
                    d.get("success", True)
                )

            else:
                return self.reply(404, {"error": "Not found"})

            self.reply(200, {"result": result})

        except (ValueError, KeyError, TypeError):
            self.reply(400, {"error": "Invalid request"})

        except Exception:
            self.reply(500, {"error": "Internal error"})

        finally:
            if db is not None:
                db.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8795)
    a = p.parse_args()

    token = os.environ.get("MNEMORA_GATEWAY_TOKEN", "")

    if len(token) < 32:
        raise SystemExit("Gateway token must contain 32+ characters")

    server = ThreadingHTTPServer(
        ("127.0.0.1", a.port), Handler
    )
    server.token = token

    print("Mnemora gateway: http://127.0.0.1:" + str(a.port))
    print("Local-only listener; use SSH forwarding remotely")
    server.serve_forever()

if __name__ == "__main__":
    main()
