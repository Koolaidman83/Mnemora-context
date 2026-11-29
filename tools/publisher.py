import hashlib
import json
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def dump(p, d):
    p.write_bytes((json.dumps(d, indent=2) + "\n").encode())

def main():
    cfg = json.loads((ROOT / "publication.json").read_text())

    subprocess.run(
        [sys.executable, str(ROOT / "tools/mcorpus.py"), "validate"],
        check=True, cwd=ROOT
    )

    registry = json.loads(
        (ROOT / "knowledge-index.json").read_text()
    )

    if registry["visibility"] != "public":
        raise ValueError("Non-public registry")

    docs = registry["documents"]
    base = cfg["transports"]["github_raw"]["base_url"]
    ids = set()

    paths = {
        "index.html", "llms.txt", "llms-full.txt",
        "knowledge-index.json", "publication.json",
        "AI-IMPORT.md",
        "knowledge/nursing/ob-peds-nclex-ontology.html",
        "docs/manifest.json", "docs/robots.txt",
        "protocols/contribution.schema.json"
    }

    for d in docs:
        rel = Path(d["path"])

        if d["visibility"] != "public":
            raise ValueError("Non-public document")

        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("Unsafe path")

        if not (rel.parts[0] == "knowledge" or
                str(rel) in ("llms.txt", "llms-full.txt")):
            raise ValueError("Forbidden path")

        if d["id"] in ids:
            raise ValueError("Duplicate ID")

        ids.add(d["id"])

        if sha(ROOT / rel) != d["sha256"]:
            raise ValueError("Registry hash mismatch: " + str(rel))

        paths.add(d["path"])

    releases = ROOT / ".publisher-releases"
    releases.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(dir=releases) as tmp:
        stage = Path(tmp) / "release"
        stage.mkdir()

        for name in sorted(paths):
            rel = Path(name)
            src = ROOT / rel

            if not src.resolve().is_relative_to(ROOT):
                raise ValueError("Path escape")

            if any((ROOT / Path(*rel.parts[:i])).is_symlink()
                   for i in range(1, len(rel.parts)+1)):
                raise ValueError("Symlink forbidden")

            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)

        catalog = ["# Mnemora Knowledge Catalog", ""]

        for d in docs:
            catalog.append(
                "- [" + d["title"] + "](" +
                base + quote(d["path"]) + ")"
            )

        (stage / "knowledge-catalog.md").write_bytes(
            ("\n".join(catalog) + "\n").encode()
        )

        dump(stage / "manifest.json", {
            "schema_version": "1.0.0",
            "project": "Mnemora",
            "visibility": "public",
            "documents": len(docs),
            "registry": "knowledge-index.json",
            "catalog": "knowledge-catalog.md",
            "entrypoint": "llms.txt",
            "transports": cfg["transports"],
            "private_memory_available": False
        })

        dump(stage / "documents.json", docs)

        with (stage / "documents.ndjson").open(
            "w", encoding="utf-8", newline="\n"
        ) as f:
            for d in docs:
                f.write(json.dumps(d) + "\n")

        (stage / "robots.txt").write_bytes(
            b"User-agent: *\nAllow: /\n"
        )

        pages = cfg["transports"]["github_pages"]["base_url"]

        sitemap = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        ]

        for name in sorted(paths):
            sitemap.append(
                "<url><loc>" + escape(pages + quote(name)) +
                "</loc></url>"
            )

        sitemap.append("</urlset>")

        (stage / "sitemap.xml").write_bytes(
            ("\n".join(sitemap) + "\n").encode()
        )

        files = []

        for p in sorted(stage.rglob("*")):
            if p.is_file():
                files.append({
                    "path": p.relative_to(stage).as_posix(),
                    "sha256": sha(p),
                    "bytes": p.stat().st_size
                })

        manifest = {
            "schema_version": "1.0.0",
            "documents": len(docs),
            "files": files
        }

        dump(stage / "snapshot-manifest.json", manifest)

        release_id = sha(stage / "snapshot-manifest.json")
        output = releases / release_id

        if output.exists():
            for f in files:
                if sha(output / f["path"]) != f["sha256"]:
                    raise ValueError("Existing release corrupted")

            if sha(output / "snapshot-manifest.json") != release_id:
                raise ValueError("Existing manifest corrupted")

        else:
            stage.rename(output)

        pointer = releases / "current.tmp"
        pointer.write_bytes((release_id + "\n").encode())
        pointer.replace(releases / "current.txt")

        print("Documents:", len(docs))
        print("Release files:", len(files))
        print("Release ID:", release_id)
        print("Release:", output)
        print("PASS: Publication preparation")

if __name__ == "__main__":
    main()
