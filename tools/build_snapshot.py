import json
import hashlib
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".publisher-test-v3"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def build(dest):
    registry = json.loads(
        (ROOT / "knowledge-index.json").read_text()
    )

    if registry["visibility"] != "public":
        raise ValueError("Registry is not public")

    paths = {
        "index.html", "llms.txt", "llms-full.txt",
        "knowledge-index.json", "knowledge-catalog.md",
        "publication.json", "AI-IMPORT.md",
        "knowledge/nursing/ob-peds-nclex-ontology.html",
        "docs/robots.txt",
        "docs/manifest.json", "manifest.json", "robots.txt"
    }

    ids = set()

    for d in registry["documents"]:
        p = ROOT / d["path"]

        assert d["visibility"] == "public"
        assert d["id"] not in ids
        assert p.resolve().is_relative_to(ROOT)
        assert sha(p) == d["sha256"]

        ids.add(d["id"])
        paths.add(d["path"])

    files = []

    for name in sorted(paths):
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"Unsafe path: {name}")

        src = ROOT / rel
        dst = dest / rel

        if any((ROOT / Path(*rel.parts[:i])).is_symlink()
               for i in range(1, len(rel.parts)+1)):
            raise ValueError(f"Symlink: {name}")

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

        assert sha(src) == sha(dst)

        files.append({
            "path": name,
            "sha256": sha(dst),
            "bytes": dst.stat().st_size
        })

    manifest = {
        "schema_version": "1.0.0",
        "visibility": "public",
        "documents": len(ids),
        "files": files
    }

    (dest / "snapshot-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8"
    )

    return manifest

with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
    a = Path(tmp) / "a"
    b = Path(tmp) / "b"
    a.mkdir()
    b.mkdir()

    first = build(a)
    second = build(b)

    assert first == second, "Non-deterministic build"

    if OUTPUT.exists():
        raise SystemExit("Existing snapshot preserved")

    a.rename(OUTPUT)

    print("Documents:", first["documents"])
    print("Snapshot files:", len(first["files"]))
    print("PASS: SHA256 integrity")
    print("PASS: Deterministic snapshot")
    print("Output:", OUTPUT)
