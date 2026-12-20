"""CI guard for a public repo (R-300, CLAUDE.md §5): no tokens/keys and no media binaries in tracked files."""
import re
import subprocess
import sys

files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split()
PATTERNS = {
    "telegram_bot_token": re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
    "aws_style_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private_key": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "cloudflare_token_assignment": re.compile(r"(CLOUDFLARE_API_TOKEN|R2_SECRET_ACCESS_KEY|YT_REFRESH_TOKEN)\s*[=:]\s*['\"][A-Za-z0-9_\-]{20,}"),
    "elevenlabs_voice_id": re.compile(r"\bvoice_id\s*[=:]\s*['\"]?[A-Za-z0-9]{20}\b"),
}
ALLOW = {"runner/tests/test_storage.py"}   # AWS's published example credentials (SigV4 test vector)
MEDIA = re.compile(r"\.(mp4|mov|mkv|webm|wav|mp3|m4a|ogg|png|jpe?g|webp|onnx|tflite)$", re.I)
bad = []
for f in files:
    if MEDIA.search(f):
        bad.append(f"{f}: media/model binary must live in private storage")
        continue
    if f in ALLOW:
        continue
    try:
        text = open(f, encoding="utf-8", errors="ignore").read()
    except (IsADirectoryError, FileNotFoundError):
        continue
    for name, rx in PATTERNS.items():
        if rx.search(text):
            bad.append(f"{f}: looks like {name}")
if bad:
    print("Repo hygiene failed:\n" + "\n".join(bad))   # file names only, never the matched value
    sys.exit(1)
print(f"OK: {len(files)} files checked")
