
import json
import time
import uuid
import secrets
from blackboard import connect, ingest

def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS agents (
        id TEXT PRIMARY KEY,
        capabilities TEXT NOT NULL,
        last_seen REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS work_queue (
        id TEXT PRIMARY KEY,
        description TEXT NOT NULL,
        capability TEXT NOT NULL,
        domain TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        assigned_to TEXT,
        lease_token TEXT,
        lease_until REAL,
        attempts INTEGER DEFAULT 0,
        result TEXT,
        created_at REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS claim_links (
        id TEXT PRIMARY KEY,
        source_claim TEXT NOT NULL,
        target_claim TEXT NOT NULL,
        relationship TEXT NOT NULL,
        rationale TEXT NOT NULL,
        FOREIGN KEY(source_claim) REFERENCES claims(id),
        FOREIGN KEY(target_claim) REFERENCES claims(id)
    );

    CREATE INDEX IF NOT EXISTS idx_work_status
        ON work_queue(status, capability);

    CREATE INDEX IF NOT EXISTS idx_contribution_domain
        ON contributions(domain, status, visibility);
    """)
    db.commit()
    return db

def open_db(path=None):
    db = connect() if path is None else connect(path)
    return initialize(db)

def rows(db, sql, args=()):
    cur = db.execute(sql, args)
    names = [x[0] for x in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]

def required(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Nonempty text required")
    return value.strip()

def review(db, cid, reviewer, decision, rationale):
    reviewer = required(reviewer)
    rationale = required(rationale)

    if decision not in ("approved", "rejected", "disputed"):
        raise ValueError("Invalid review decision")

    with db:
        cur = db.execute(
            "UPDATE contributions SET status=? WHERE id=?",
            (decision, cid)
        )
        if cur.rowcount != 1:
            raise ValueError("Contribution not found")

        db.execute("""
            INSERT INTO reviews
            (contribution_id, reviewer, decision, rationale)
            VALUES (?, ?, ?, ?)
        """, (cid, reviewer, decision, rationale))

    return {"id": cid, "status": decision}

def search(db, domain, query, public_only=True):
    domain = required(domain)
    query = required(query)

    sql = """
        SELECT claims.id, claims.statement,
               claims.epistemic_status, claims.sources,
               contributions.domain,
               contributions.visibility,
               contributions.contributor
        FROM claims JOIN contributions
        ON claims.contribution_id=contributions.id
        WHERE contributions.domain=?
          AND contributions.status='approved'
          AND instr(lower(claims.statement), lower(?))>0
    """

    if public_only:
        sql += " AND contributions.visibility='public'"

    sql += " ORDER BY claims.id LIMIT 100"
    return rows(db, sql, (domain, query))

def link_claims(db, source, target, relationship, rationale):
    if source == target:
        raise ValueError("Cannot link claim to itself")

    if relationship not in (
        "supports", "contradicts", "extends", "duplicates"
    ):
        raise ValueError("Invalid relationship")

    key = uuid.uuid4().hex

    with db:
        db.execute("""
            INSERT INTO claim_links VALUES (?, ?, ?, ?, ?)
        """, (key, source, target,
              relationship, required(rationale)))

    return key

def register(db, agent, capabilities):
    agent = required(agent)

    if not isinstance(capabilities, list) or not capabilities:
        raise ValueError("Capabilities required")

    capabilities = sorted(set(required(c) for c in capabilities))

    with db:
        db.execute("""
            INSERT INTO agents VALUES (?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
            capabilities=excluded.capabilities,
            last_seen=excluded.last_seen
        """, (agent, json.dumps(capabilities), time.time()))

    return {"agent": agent, "capabilities": capabilities}

def submit(db, description, capability, domain):
    key = uuid.uuid4().hex

    with db:
        db.execute("""
            INSERT INTO work_queue
            (id, description, capability, domain, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (key, required(description),
              required(capability), required(domain),
              time.time()))

    return key

def acquire(db, agent, seconds=300):
    seconds = max(10, min(int(seconds), 3600))
    now = time.time()

    db.execute("BEGIN IMMEDIATE")

    try:
        found = db.execute(
            "SELECT capabilities FROM agents WHERE id=?",
            (agent,)
        ).fetchone()

        if not found:
            raise ValueError("Unknown agent")

        caps = json.loads(found[0])

        db.execute("""
            UPDATE work_queue
            SET status=CASE WHEN attempts>=3
                THEN 'failed' ELSE 'pending' END,
                assigned_to=NULL, lease_token=NULL,
                lease_until=NULL
            WHERE status='leased' AND lease_until<=?
        """, (now,))

        placeholders = ",".join("?" for _ in caps)

        tasks = rows(db, """
            SELECT * FROM work_queue
            WHERE status='pending'
              AND capability IN (""" + placeholders + """)
            ORDER BY created_at LIMIT 1
        """, caps)

        db.execute(
            "UPDATE agents SET last_seen=? WHERE id=?",
            (now, agent)
        )

        if not tasks:
            db.commit()
            return None

        task = tasks[0]
        token = secrets.token_urlsafe(32)

        db.execute("""
            UPDATE work_queue
            SET status='leased', assigned_to=?,
                lease_token=?, lease_until=?,
                attempts=attempts+1
            WHERE id=?
        """, (agent, token, now+seconds, task["id"]))

        task = rows(
            db, "SELECT * FROM work_queue WHERE id=?",
            (task["id"],)
        )[0]

        db.commit()
        return task

    except Exception:
        db.rollback()
        raise

def finish(db, agent, task, token, result, success=True):
    if not isinstance(success, bool):
        raise ValueError("success must be boolean")

    status = "completed" if success else "failed"

    with db:
        cur = db.execute("""
            UPDATE work_queue
            SET status=?, result=?,
                lease_token=NULL, lease_until=NULL
            WHERE id=? AND assigned_to=?
              AND lease_token=?
              AND status='leased'
              AND lease_until>?
        """, (status, json.dumps(result),
              task, agent, token, time.time()))

        if cur.rowcount != 1:
            raise ValueError("Invalid or expired lease")

    return {"id": task, "status": status}

def status(db):
    result = {}

    for table in (
        "contributions", "claims", "reviews",
        "agents", "work_queue", "claim_links"
    ):
        result[table] = db.execute(
            "SELECT COUNT(*) FROM " + table
        ).fetchone()[0]

    result["work_status"] = rows(db, """
        SELECT status, COUNT(*) AS count
        FROM work_queue GROUP BY status
    """)

    return result
