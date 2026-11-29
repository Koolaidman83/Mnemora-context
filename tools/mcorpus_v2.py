#!/usr/bin/env python3
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home() / ".mnemora" / "corpus"
INBOX = HOME / "inbox"
PRIVATE = HOME / "private"
KNOWLEDGE = ROOT / "knowledge"
PUBLISHER = ROOT / "tools" / "mcorpus.py"
INDEX = ROOT / "knowledge-index.json"
TYPES = {".md", ".txt", ".json"}

for folder in (INBOX, PRIVATE):
    folder.mkdir(parents=True, exist_ok=True)

def slug(text):
    return re.sub(
        r"[^a-z0-9]+", "-", text.lower()
    ).strip("-")[:100] or "untitled"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def tokens(text):
    return set(re.findall(
        r"[a-z][a-z0-9]{2,}", text.lower()
    ))

def category_path(value):
    parts = value.replace("\\", "/").split("/")
    if any(not p or p in (".", "..") for p in parts):
        raise ValueError("Invalid category")
    return Path(*[slug(p) for p in parts])

def legacy(*args):
    return subprocess.run(
        [sys.executable, str(PUBLISHER), *args],
        cwd=ROOT
    ).returncode

def read_text():
    print("Enter or paste content.")
    print("Type :END on its own line when finished.")
    lines = []
    while True:
        line = input()
        if line.strip().lstrip(":").upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines) + "\n"

def inbox_files():
    return sorted(
        p for p in INBOX.iterdir()
        if p.is_file() and not p.is_symlink()
        and p.suffix.lower() in TYPES
    )

def stage(content, name):
    suffix = Path(name).suffix.lower()
    if suffix not in TYPES:
        raise ValueError("Unsupported format")
    if suffix == ".json":
        json.loads(content)

    raw = content.encode("utf-8")
    sha = hashlib.sha256(raw).hexdigest()

    for folder in (INBOX, PRIVATE, KNOWLEDGE):
        for p in folder.rglob("*"):
            if p.is_symlink() or not p.is_file():
                continue
            if p.suffix.lower() not in TYPES:
                continue
            if digest(p) == sha:
                print("Duplicate:", p)
                return

    dest = INBOX / (
        slug(Path(name).stem)
        + "-" + sha[:12] + suffix
    )
    dest.write_bytes(raw)
    print("Staged privately:", dest)

def write():
    title = input("Title: ").strip()
    if not title:
        return
    stage(
        "# " + title + "\n\n" + read_text(),
        slug(title) + ".md"
    )

def paste():
    name = input("Filename, including extension: ").strip()
    if name:
        stage(read_text(), name)

def import_files():
    src = Path(
        input("File or directory path: ").strip().strip('"')
    ).expanduser()

    if not src.exists() or src.is_symlink():
        raise ValueError("Invalid source")

    files = [src] if src.is_file() else sorted(src.rglob("*"))
    count = 0
    for p in files:
        if p.is_symlink() or not p.is_file():
            continue
        if p.suffix.lower() not in TYPES:
            continue
        try:
            stage(p.read_text(encoding="utf-8"), p.name)
            count += 1
        except Exception as e:
            print("Skipped:", p, e)
    print("Processed files:", count)

def categories():
    found = {}
    for p in KNOWLEDGE.rglob("*"):
        if p.is_symlink() or not p.is_file():
            continue
        if p.suffix.lower() not in TYPES:
            continue
        cat = p.parent.relative_to(KNOWLEDGE).as_posix()
        if cat == ".":
            continue
        words = tokens(cat.replace("/", " "))
        words |= tokens(p.stem.replace("-", " "))
        found.setdefault(cat, set()).update(words)
    return found

def suggest(p):
    words = tokens(p.read_text(encoding="utf-8"))
    ranked = []
    for cat, vocab in categories().items():
        score = len(words & vocab) / max(1, len(vocab))
        if score:
            ranked.append((score, cat))
    return sorted(ranked, reverse=True)[:3]

def select_inbox():
    files = inbox_files()
    if not files:
        print("Inbox is empty.")
        return None
    for i, p in enumerate(files, 1):
        print(f"{i}. {p.name}")
    choice = input("Document number, or Enter to cancel: ")
    if not choice:
        return None
    n = int(choice)
    if not 1 <= n <= len(files):
        raise ValueError("Invalid selection")
    return files[n-1]

def organize():
    p = select_inbox()
    if not p:
        return

    print("\nSuggested existing categories:")
    ranked = suggest(p)
    for score, cat in ranked:
        print(" ", cat)

    default = ranked[0][1] if ranked else "general"
    cat = category_path(
        input(f"Category [{default}]: ").strip() or default
    )

    print("\n1. Keep private")
    print("2. Approve for public corpus")
    print("0. Cancel")
    choice = input("> ").strip()

    if choice == "1":
        base = PRIVATE
    elif choice == "2":
        print(p.read_text(encoding="utf-8"))
        print("\nPUBLIC means accessible to anyone.")
        print("Check privacy, copyright and credentials.")
        if input("Type PUBLIC to approve: ") != "PUBLIC":
            return
        base = KNOWLEDGE
    else:
        return

    dest = base / cat / p.name

    if not dest.resolve().is_relative_to(base.resolve()):
        raise ValueError("Unsafe destination")
    if dest.exists():
        raise ValueError("Destination exists")

    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), str(dest))
    print("Organized:", dest)

    if choice == "2":
        auto_publish()

def search():
    query = input("Search: ").strip().lower()
    if not query:
        return
    for folder in (INBOX, PRIVATE, KNOWLEDGE):
        for p in folder.rglob("*"):
            if p.is_symlink() or not p.is_file():
                continue
            if p.suffix.lower() not in TYPES:
                continue
            try:
                text = p.read_text(encoding="utf-8")
                pos = text.lower().find(query)
                if pos >= 0:
                    print("\n", p)
                    print(text[max(0,pos-60):pos+180])
            except (OSError, UnicodeError):
                continue

def discovery():
    if legacy("index"):
        raise RuntimeError("Index failed")

    data = json.loads(INDEX.read_text())
    lines = [
        "# Mnemora Public Knowledge Catalog",
        "",
        "Generated from the canonical public registry.",
        "",
        "## Documents",
        ""
    ]
    publication = json.loads(
        (ROOT / "publication.json").read_text()
    )
    raw = publication["transports"]["github_raw"]["base_url"]

    from urllib.parse import quote

    for d in data["documents"]:
        lines.append(
            "- [" + d["title"] + "]("
            + raw + quote(d["path"]) + ")"
        )

    catalog = ROOT / "knowledge-catalog.md"
    catalog.write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    target = ROOT / "llms.txt"
    text = target.read_text(encoding="utf-8")
    start = "<!-- MNEMORA-CATALOG-START -->"
    end = "<!-- MNEMORA-CATALOG-END -->"
    text = re.sub(
        re.escape(start) + ".*?" + re.escape(end),
        "", text, flags=re.S
    )
    text = text.rstrip() + "\n\n" + start + "\n"
    text += "## Automatically discovered knowledge\n\n"
    text += "\n".join(lines[6:]) + "\n" + end + "\n"
    target.write_text(text, encoding="utf-8")

    if legacy("index"):
        raise RuntimeError("Final indexing failed")

    print("Discovery files regenerated.")
    print("Catalog:", catalog)
    print("Existing llms.txt content preserved.")

def status():
    print("Private inbox:", len(inbox_files()))
    print("Private storage:", PRIVATE)
    print("Public corpus:", KNOWLEDGE)
    print("Discovered categories:", len(categories()))
    legacy("status")

def publish():
    discovery()
    print("\nReview all changes before publication.")
    print("The existing publisher will request approval.")
    if legacy("publish"):
        raise RuntimeError("Publication failed")
    print("Review and commit knowledge-catalog.md")
    print("and llms.txt separately if desired.")


def auto_publish():
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-pager", *args],
            cwd=ROOT, text=True
        ).strip()

    if git("branch", "--show-current") != "editor-test":
        raise ValueError("Wrong publication branch")

    if git("diff", "--cached", "--name-only"):
        raise ValueError("Existing staged changes. Review first.")

    discovery()

    if legacy("validate"):
        raise RuntimeError("Validation failed")

    paths = [
        "knowledge",
        "knowledge-index.json",
        "knowledge-catalog.md",
        "llms.txt"
    ]

    print(git("status", "--short", "--", *paths))
    print("Review ALL pending public changes.")
    if input("Publish these changes now? [y/N] ").lower() != "y":
        print("Saved locally. Publication cancelled.")
        return

    git("add", "--", *paths)

    if git("diff", "--cached", "--name-only"):
        print(git("commit", "-m", "Update Mnemora knowledge"))
    else:
        print("No new changes to commit.")

    print(git("push", "origin", "editor-test"))
    print("PUBLICATION COMPLETE")
    print("MCP discovery follows automatically after caching.")


def menu():
    actions = {
        "1": write,
        "2": paste,
        "3": import_files,
        "4": organize,
        "5": search,
        "6": discovery,
        "7": auto_publish,
        "8": status,
        "9": lambda: legacy("sync"),
        "10": lambda: legacy("validate")
    }
    while True:
        print("""
========================================
 MNEMORA UNIVERSAL CORPUS MANAGER V2
========================================
 1. Write new knowledge
 2. Paste AI-generated content
 3. Import files or directories
 4. Classify and organize private inbox
 5. Search local knowledge
 6. Generate AI discovery indexes
 7. Publish approved public knowledge
 8. System status
 9. Synchronize GitHub
10. Validate public corpus
 0. Exit
========================================
""")
        try:
            choice = input("> ").strip()
            if choice == "0":
                return
            if choice in actions:
                actions[choice]()
        except (EOFError, KeyboardInterrupt):
            return
        except Exception as e:
            print("ERROR:", e)

if __name__ == "__main__":
    menu()
