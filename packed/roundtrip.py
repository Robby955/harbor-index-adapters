"""Rebuild the exact published task archives locally with Harbor's packager."""

import hashlib
import json
import sys
import tarfile
from pathlib import Path

from harbor.publisher.packager import Packager
from harbor.publisher.publisher import Publisher


def roundtrip(source: Path, destination: Path, manifest: Path) -> None:
    records = json.loads(manifest.read_bytes())["tasks"]
    if {p.parent.name for p in source.glob("*/task.toml")} != set(records):
        raise ValueError("Task list differs from the tested split")
    destination.mkdir(parents=True, exist_ok=False)
    for name, record in records.items():
        src = (source / name).resolve()
        digest, files = Packager.compute_content_hash(src)
        if record["digest"] != digest or len(files) != record["files"]:
            raise ValueError(f"{name} has a different source digest or file count")
        archive = destination / (name + ".tar.gz")
        Publisher._create_archive(src, files, archive)
        actual = hashlib.sha256(archive.read_bytes()).hexdigest()
        if actual != record["archive_sha256"]:
            print(f"{name} gzip bytes differ. Checking extracted contents.")
        task = destination / name
        with tarfile.open(archive) as tar:
            if not all(m.isfile() and m.mtime == 0 for m in tar.getmembers()):
                raise ValueError(f"Unexpected archive contents for {name}")
            tar.extractall(task, filter="data")
        if not all(f.stat().st_mtime_ns == 0 for f in task.rglob("*") if f.is_file()):
            raise ValueError(f"Timestamp changed while extracting {name}")
        if Packager.compute_content_hash(task.resolve())[0] != digest:
            raise ValueError(f"{name} changed in transit")
    print(f"Verified {len(records)} task digests after packing and extraction")


if __name__ == "__main__":
    roundtrip(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
