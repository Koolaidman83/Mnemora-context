
import argparse
import json
import os
import urllib.request

def request(base, token, route, data):
    req = urllib.request.Request(
        base.rstrip("/") + route,
        data=json.dumps(data).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=[
        "register", "acquire", "finish", "contribute"
    ])
    p.add_argument("args", nargs="*")
    p.add_argument("--url", default="http://127.0.0.1:8795")
    a = p.parse_args()

    token = os.environ.get("MNEMORA_GATEWAY_TOKEN", "")

    if not token:
        raise SystemExit("Set MNEMORA_GATEWAY_TOKEN")

    v = a.args

    if a.command == "register":
        route = "/agent/register"
        data = {"agent": v[0], "capabilities": v[1:]}

    elif a.command == "acquire":
        route = "/task/acquire"
        data = {"agent": v[0]}

    elif a.command == "finish":
        route = "/task/finish"
        data = {
            "agent": v[0], "task": v[1],
            "token": v[2], "result": json.loads(v[3])
        }

    else:
        from pathlib import Path
        route = "/contribute"
        data = json.loads(
            Path(v[0]).read_text(encoding="utf-8-sig")
        )

    print(json.dumps(
        request(a.url, token, route, data), indent=2
    ))

if __name__ == "__main__":
    main()
