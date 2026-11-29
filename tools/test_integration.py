import tempfile
from pathlib import Path
from blackboard import connect, ingest, validate

with tempfile.TemporaryDirectory() as tmp:
    db = connect(Path(tmp) / "test.sqlite3")

    sample = {
        "schema_version": "1.0.0",
        "contributor": "integration-test",
        "domain": "engineering",
        "visibility": "private",
        "review_status": "pending",
        "claims": [{
            "statement": "Synthetic test claim",
            "epistemic_status": "hypothesis",
            "sources": []
        }]
    }

    first = ingest(db, sample)
    second = ingest(db, sample)

    assert first == second
    assert db.execute(
        "SELECT COUNT(*) FROM contributions"
    ).fetchone()[0] == 1

    assert db.execute(
        "SELECT COUNT(*) FROM claims"
    ).fetchone()[0] == 1

    assert db.execute(
        "SELECT status FROM contributions"
    ).fetchone()[0] == "pending"

    sample["review_status"] = "approved"

    try:
        validate(sample)
    except ValueError:
        pass
    else:
        raise AssertionError("Review bypass accepted")

    db.close()

print("PASS: Contribution ingestion")
print("PASS: Deduplication")
print("PASS: Pending review enforcement")
print("PASS: SQLite Blackboard")
