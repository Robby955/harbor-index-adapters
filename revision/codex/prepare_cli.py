"""Install pinned Linux binaries for read-only Harbor bind mounts, outside task files."""

import base64
import hashlib
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

digests = {
    "arm64": "9z17t4bbUJ9UCIb49O4PoA+ki+45q3rd8nZ8PeH6sYnlKkBld/Xpo/OS3h3Ti954+foshX4o7k5TCU8N7zzqQA==",
    "amd64": "l66NZkQgdk2C3pbcfULDz42yEUB581MVA6I+Y43Wp4OIqEy73HCdmZ0GTjeAHY2ycuH4N00d9VsLrwT1jxshTw==",
}
arch = sys.argv[1]
dist = {"arm64": "arm64", "amd64": "x64"}[arch]
folder = Path("cli").resolve()
folder.mkdir(exist_ok=True)
pkg = folder / f"codex-linux-{dist}.tgz"
if not pkg.exists():
    url = f"https://registry.npmjs.org/@openai/codex/-/codex-0.171.0-linux-{dist}.tgz"
    with urllib.request.urlopen(url, timeout=120) as http:
        pkg.write_bytes(http.read())
if hashlib.sha512(pkg.read_bytes()).digest() != base64.b64decode(digests[arch]):
    raise ValueError("Codex package integrity check failed")
mounts = []
with tarfile.open(pkg) as t:
    for name in ["codex", "rg"]:
        [item] = [m for m in t if m.name.endswith("/" + name) and m.isfile()]
        f = folder / name
        if f.is_symlink():
            raise ValueError("Refusing linked destination")
        data = t.extractfile(item).read()
        if not f.exists():
            f.write_bytes(data)
        if f.read_bytes() != data:
            raise ValueError("Existing binary differs")
        f.chmod(0o755)
        mounts.append(
            {
                "type": "bind",
                "source": str(f),
                "target": "/usr/local/bin/" + name,
                "read_only": True,
            }
        )
print(json.dumps(mounts))
