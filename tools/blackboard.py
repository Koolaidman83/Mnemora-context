import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

DB = Path.home() / ".mnemora" / "blackboard.sqlite3"

def connect(path=DB):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS contributions (
        id TEXT PRIMARY KEY,
        contributor TEXT NOT NULL,
        domain TEXT NOT NULL,
        visibility TEXT NOT NULL,
        payload TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS claims (
        id TEXT PRIMARY KEY,
        contribution_id TEXT NOT NULL,
        statement TEXT NOT NULL,
        epistemic_status TEXT NOT NULL,
        sources TEXT NOT NULL,
        FOREIGN KEY(contribution_id)
            REFERENCES contributions(id)
    );
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY,
        description TEXT NOT NULL,
        capability TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        assigned_to TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY,
        contribution_id TEXT NOT NULL,
        reviewer TEXT NOT NULL,
        decision TEXT NOT NULL,
        rationale TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(contribution_id)
            REFERENCES contributions(id)
    );
    """)
    return db

def validate(d):
    if not isinstance(d, dict):
        raise ValueError("Expected JSON object")

    if d.get("schema_version") != "1.0.0":
        raise ValueError("Unsupported schema")

    for key in ("contributor", "domain"):
        if not isinstance(d.get(key), str) or not d[key].strip():
            raise ValueError("Missing " + key)

    if d.get("visibility") not in (
        "public", "private", "restricted"
    ):
        raise ValueError("Invalid visibility")

    if d.get("review_status") != "pending":
        raise ValueError("Human review required")

    claims = d.get("claims")

    if not isinstance(claims, list) or not claims:
        raise ValueError("No claims")

    for c in claims:
        if not isinstance(c, dict):
            raise ValueError("Invalid claim")

        if not isinstance(c.get("statement"), str) or not c["statement"].strip():
            raise ValueError("Empty claim")

        if c.get("epistemic_status") not in (
            "documented", "inferred", "hypothesis", "disputed"
        ):
            raise ValueError("Invalid epistemic status")

        sources = c.get("sources")

        if not isinstance(sources, list) or not all(
            isinstance(x, str) for x in sources
        ):
            raise ValueError("Invalid sources")

        if c["epistemic_status"] == "documented" and not sources:
            raise ValueError("Documented claims require sources")

def ingest(db, d):
    validate(d)
    raw = json.dumps(d, sort_keys=True, ensure_ascii=False)
    cid = hashlib.sha256(raw.encode()).hexdigest()

    with db:
        db.execute(
            """INSERT OR IGNORE INTO contributions
            (id, contributor, domain, visibility, payload)
            VALUES (?, ?, ?, ?, ?)""",
            (cid, d["contributor"], d["domain"],
             d["visibility"], raw)
        )

        for i, c in enumerate(d["claims"]):
            key = hashlib.sha256(
                (cid + ":" + str(i)).encode()
            ).hexdigest()

            db.execute(
                """INSERT OR IGNORE INTO claims
                VALUES (?, ?, ?, ?, ?)""",
                (key, cid, c["statement"],
                 c["epistemic_status"],
                 json.dumps(c["sources"]))
            )

    return cid

def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=[
        "init", "status", "ingest", "queue"
    ])
    p.add_argument("source", nargs="?")
    a = p.parse_args()

    db = connect()

    if a.command == "ingest":
        if not a.source:
            p.error("JSON contribution required")
        d = json.loads(Path(a.source).read_text(encoding="utf-8-sig"))
        print("Pending contribution:", ingest(db, d))

    elif a.command == "queue":
        for row in db.execute(
            "SELECT id, domain, status FROM contributions"
        ):
            print(*row)

    else:
        print("Database:", DB)
        for table in ("contributions", "claims", "tasks", "reviews"):
            print(table, db.execute(
                "SELECT COUNT(*) FROM " + table
            ).fetchone()[0])

    db.close()

if __name__ == "__main__":
    main()
