
import argparse
import json
import sys
import subprocess
from pathlib import Path
from coordination import (
    open_db, ingest, review, search, register,
    submit, acquire, finish, status, rows, link_claims
)

def main():
    p = argparse.ArgumentParser(prog="mnemora")
    p.add_argument("command", choices=[
        "status", "ingest", "review", "queue",
        "search", "register", "submit", "acquire",
        "finish", "agents", "tasks", "publish",
        "serve", "link", "history"
    ])
    p.add_argument("args", nargs="*")
    a = p.parse_args()
    v = a.args

    if a.command in ("publish", "serve"):
        script = (
            "publisher.py" if a.command == "publish"
            else "gateway.py"
        )
        raise SystemExit(subprocess.call([
            sys.executable,
            str(Path(__file__).with_name(script)), *v
        ]))

    db = open_db()

    try:
        if a.command == "status":
            result = status(db)

        elif a.command == "ingest":
            raw = (
                sys.stdin.read() if v[0] == "-"
                else Path(v[0]).read_text(encoding="utf-8-sig")
            )
            result = {"id": ingest(db, json.loads(raw))}

        elif a.command == "review":
            result = review(db, *v)

        elif a.command == "queue":
            result = rows(db, """
                SELECT id, contributor, domain, visibility, status
                FROM contributions WHERE status='pending'
            """)

        elif a.command == "search":
            result = search(db, v[0], v[1])

        elif a.command == "register":
            result = register(db, v[0], v[1:])

        elif a.command == "submit":
            result = {"id": submit(db, *v)}

        elif a.command == "acquire":
            result = acquire(db, v[0])

        elif a.command == "finish":
            result = finish(
                db, v[0], v[1], v[2], json.loads(v[3])
            )

        elif a.command == "agents":
            result = rows(db, "SELECT * FROM agents")

        elif a.command == "tasks":
            result = rows(db, """
                SELECT id, description, capability,
                       domain, status, assigned_to, attempts
                FROM work_queue
            """)

        elif a.command == "link":
            result = {"id": link_claims(db, *v)}

        elif a.command == "history":
            result = rows(db, """
                SELECT * FROM reviews WHERE contribution_id=?
                ORDER BY id
            """, (v[0],))

        print(json.dumps(result, indent=2, ensure_ascii=False))

    finally:
        db.close()

if __name__ == "__main__":
    main()
