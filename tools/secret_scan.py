"""Scan every commit (all branches) for secrets, credentials, .env files and real-looking Indian mobile numbers.

    python tools/secret_scan.py

Report only: matches are masked, and history is never rewritten.
"""
import re, subprocess, sys, collections
PATTERNS = {
    "Groq key": r"gsk_[A-Za-z0-9]{20,}",
    "Anthropic key": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "OpenAI-style key": r"\bsk-(?:proj-)?[A-Za-z0-9]{20,}",
    "AWS access key": r"\bAKIA[0-9A-Z]{16}\b",
    "Google API key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    "Slack token": r"\bxox[abpr]-[A-Za-z0-9-]{10,}",
    "Private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "Postgres URL with password": r"postgres(?:ql)?://[^:\s/]+:[^@\s]{6,}@",
    "Sarvam key": r"\bsk_[a-z0-9]{8}_[A-Za-z0-9]{20,}",
    "Assigned secret": r"(?i)\b(?:api[_-]?key|secret|token|auth[_-]?key|password|passwd)\s*[=:]\s*['\"]?[A-Za-z0-9_\-+/]{16,}",
    "Real Indian mobile": r"(?<![\d.])(?:\+91[\s-]?|91)?[6-9]\d{9}(?![\d.])",
}
ALLOW = re.compile(r"test-only|not-a-key|x{8,}|example|placeholder|YOUR_|<|\$\{|os\.getenv|process\.env|getenv|environ")
def mask(s): return s[:6] + "…" + s[-2:] if len(s) > 10 else s[:2] + "…"
log = subprocess.run(["git", "log", "--all", "-p", "--no-color", "--format=COMMIT %H %ad", "--date=short"],
                     capture_output=True, text=True, errors="replace").stdout
commit, path = None, None
hits = collections.defaultdict(list)
env_files = set()
for line in log.splitlines():
    if line.startswith("COMMIT "):
        commit = line.split()[1][:8] + " " + line.split()[2]; continue
    if line.startswith("+++ b/"):
        path = line[6:]
        if re.search(r"(^|/)\.env($|\.)", path) and not path.endswith(".example"):
            env_files.add((path, commit))
        continue
    if not line.startswith("+") or line.startswith("+++"):
        continue
    text = line[1:]
    for name, pattern in PATTERNS.items():
        for m in re.finditer(pattern, text):
            if name in ("Assigned secret", "Real Indian mobile") and ALLOW.search(text):
                continue
            hits[name].append((path, commit, mask(m.group(0))))
print("Commits scanned:", log.count("\nCOMMIT ") + (1 if log.startswith("COMMIT ") else 0))
print(".env files ever added:", sorted(env_files) or "none")
for name in PATTERNS:
    found = hits.get(name, [])
    files = collections.Counter(p for p, _, _ in found)
    print(f"{name}: {len(found)}", ("" if not found else "| files: " + ", ".join(f"{f} ({n})" for f, n in files.most_common(8))))
    for p, c, m in found[:4]:
        print(f"    {c} {p}: {m}")
