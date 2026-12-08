import subprocess
from pathlib import Path

ROOT = None  # set by the investigator


def _safe_path(path):
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT) or ".git" in full.relative_to(ROOT).parts:
        raise ValueError("Path is outside the allowed repo files")
    return full


def _git(*args):
    r = subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True,
        encoding="utf-8", errors="replace", timeout=60,
    )
    if r.returncode not in (0, 1):  # 1 means "no match" for git grep
        raise ValueError(r.stderr.strip())
    return r.stdout


def search_code(query):
    lines = _git("grep", "-n", "-i", "-I", "-F", "-e", query).splitlines()
    return "\n".join(line[:200] for line in lines[:40]) or "No matches"


def read_file(path, start_line):
    lines = _safe_path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    first = max(start_line, 1)
    chunk = lines[first - 1:first + 119]
    return "\n".join(f"{first + i}: {line}" for i, line in enumerate(chunk)) or "No lines there"


def file_history(path):
    _safe_path(path)
    return _git("log", "-n", "10", "--oneline", "--", path) or "No history"