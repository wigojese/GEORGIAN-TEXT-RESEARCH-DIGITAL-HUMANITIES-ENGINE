"""Keep private data, keys and large files out of the public repository. Standard library only, so the git hook always works."""
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

MAX_BYTES = 1_000_000
# Folders that may hold data on a researcher's machine. Only data/sample and data/pilot are public.
BLOCKED_PATH = re.compile(r"^data/(?!sample/|pilot/)|(^|/)(store|uploads|corpora)/|(^|/)\.env(\.|$)|(^|/)(credentials|secrets?)\.[a-z]+$|(^|/)id_(rsa|ed25519)$")
BLOCKED_SUFFIX = re.compile(r"\.(pdf|docx?|epub|djvu|mobi|rtf|zip|7z|rar|dump|sqlite3?|db|pem|key|p12)$", re.I)
ALLOWED = re.compile(r"^tests/fixtures/")
SECRETS = {
    "Anthropic key": rb"sk-ant-[A-Za-z0-9_\-]{20,}", "OpenAI key": rb"sk-(?:proj-)?[A-Za-z0-9]{32,}", "GitHub token": rb"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}",
    "AWS key": rb"AKIA[0-9A-Z]{16}", "Google key": rb"AIza[0-9A-Za-z_\-]{35}", "private key": rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", "password in an address": rb"postgres(?:ql)?://[^\s:/@'\"]+:[^\s@'\"]+@",
}


class Finding(NamedTuple):
    path: str
    reason: str


def _git(root, *args) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout


def check(root=".", staged=False) -> list[Finding]:
    """Look at what git would publish: the staged content, or every tracked file."""
    root = Path(root)
    args = ["diff", "--cached", "--name-only", "--diff-filter=d", "-z"] if staged else ["ls-files", "-z"]
    out = []
    for name in filter(None, _git(root, *args).decode().split("\0")):
        if not ALLOWED.search(name):
            if BLOCKED_PATH.search(name):
                out.append(Finding(name, "this place is for private data"))
                continue
            if BLOCKED_SUFFIX.search(name):
                out.append(Finding(name, "this kind of file does not belong in the public repository"))
                continue
        content = _git(root, "cat-file", "blob", f":{name}")
        if len(content) > MAX_BYTES:
            out.append(Finding(name, f"larger than {MAX_BYTES} bytes"))
        for what, pattern in SECRETS.items():
            if re.search(pattern, content):
                out.append(Finding(name, f"looks like it contains a secret: {what}"))
    return out


def main(argv=None) -> int:
    findings = check(".", staged="--staged" in (argv if argv is not None else sys.argv[1:]))
    for f in findings:
        print(f"{f.path}: {f.reason}", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
