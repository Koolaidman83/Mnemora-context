
import tempfile
import time
from pathlib import Path
from coordination import *

with tempfile.TemporaryDirectory() as tmp:
    db = open_db(Path(tmp) / "test.sqlite3")

    def envelope(domain, visibility="public"):
        return {
            "schema_version": "1.0.0",
            "contributor": "test-agent",
            "domain": domain,
            "visibility": visibility,
            "review_status": "pending",
            "claims": [{
                "statement": "Synthetic test knowledge",
                "epistemic_status": "hypothesis",
                "sources": []
            }]
        }

    cid = ingest(db, envelope("engineering"))

    assert not search(db, "engineering", "Synthetic")

    review(db, cid, "test-human", "approved", "Test approval")

    assert len(search(db, "engineering", "Synthetic")) == 1
    assert not search(db, "clinical", "Synthetic")

    private = ingest(db, envelope("engineering", "private"))
    review(db, private, "test-human", "approved", "Private test")

    assert len(search(db, "engineering", "Synthetic")) == 1

    print("PASS: Human review gate")
    print("PASS: Domain isolation")
    print("PASS: Private retrieval exclusion")

    review(db, cid, "test-human", "disputed", "Test dispute")
    assert not search(db, "engineering", "Synthetic")

    print("PASS: Review revocation")

    register(db, "worker-a", ["python"])
    register(db, "worker-b", ["inference"])

    task = submit(db, "Synthetic computation", "python", "engineering")

    assert acquire(db, "worker-b") is None

    lease = acquire(db, "worker-a")
    assert lease["id"] == task
    assert acquire(db, "worker-a") is None

    try:
        finish(db, "worker-b", task, lease["lease_token"], {})
    except ValueError:
        pass
    else:
        raise AssertionError("Wrong worker accepted")

    finish(db, "worker-a", task, lease["lease_token"], {"ok": True})

    print("PASS: Capability matching")
    print("PASS: Exclusive task lease")
    print("PASS: Worker result collection")

    task2 = submit(db, "Recovery test", "python", "engineering")
    lease2 = acquire(db, "worker-a")

    with db:
        db.execute(
            "UPDATE work_queue SET lease_until=? WHERE id=?",
            (time.time()-1, task2)
        )

    recovered = acquire(db, "worker-a")

    assert recovered["id"] == task2
    assert recovered["lease_token"] != lease2["lease_token"]
    assert recovered["attempts"] == 2

    try:
        finish(db, "worker-a", task2, lease2["lease_token"], {})
    except ValueError:
        pass
    else:
        raise AssertionError("Stale lease accepted")

    finish(db, "worker-a", task2, recovered["lease_token"], {})

    print("PASS: Expired task recovery")
    print("PASS: Stale lease rejection")

    db.close()

print("ALL V4 DATABASE TESTS PASSED")
