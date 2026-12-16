"""Pack both CMT revisions, check every build context and optionally build 013 then 015."""

import argparse
import json
import os
import secrets
import subprocess
import sys
import tarfile
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from harbor.publisher.packager import Packager
from harbor.publisher.publisher import Publisher


def unpack(src: Path, dest: Path) -> tuple[str, dict[str, str]]:
    digest, files = Packager.compute_content_hash(src)
    assert len(files) == 15, src.name
    dest.mkdir(parents=True)
    archive = dest / "pack.tar.gz"
    Publisher._create_archive(src, files, archive)
    with tarfile.open(archive) as tar:
        assert all(m.isfile() and m.mtime == 0 for m in tar)
        tar.extractall(dest, filter="data")
    actual, packed = Packager.compute_content_hash(dest)
    assert actual == digest
    assert all(p.stat().st_mtime_ns == 0 for p in packed)
    return digest, {
        p.relative_to(dest).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in packed
    }


def check(old: Path, new: Path, root: Path) -> dict:
    names = [f"cmt-{i:03d}" for i in range(50)]
    for src in (old, new):
        assert sorted(p.name for p in src.glob("cmt-*") if p.is_dir()) == names
    shared = {}
    rows = {}
    for i, task in enumerate(names):
        previous, before = unpack(old / task, root / "before" / task)
        updated, after = unpack(new / task, root / "after" / task)
        path = f"tests/reference-{task}.json"
        ref = (root / "after" / task / path).read_bytes()
        assert json.loads(ref)["index"] == i
        assert sorted(k for k in after if k.startswith("tests/reference")) == [path]
        for k, digest in after.items():
            if k.startswith("tests/") and k != path:
                assert shared.setdefault(k, digest) == digest, (task, k)
        assert {k for k in after if k.startswith("tests/")} == {*shared, path}
        assert len(shared) == 10
        assert before.pop("tests/Dockerfile") != after.pop("tests/Dockerfile")
        after["tests/reference.json"] = after.pop(path)
        assert before == after, task
        rows[task] = {
            "before": previous,
            "after": updated,
            "reference_bytes": len(ref),
            "reference_sha256": before["tests/reference.json"],
        }
    distinct = {r["reference_sha256"] for r in rows.values()}
    assert len(distinct) == 50
    sizes = Counter(r["reference_bytes"] for r in rows.values())
    return {
        "tasks": rows,
        "shared_tests_sha256": shared,
        "unique_references": len(distinct),
        "same_size_pairs": sum(n * (n - 1) // 2 for n in sizes.values()),
    }


def probe(root: Path, results: dict) -> None:
    """Keep one Compose project and buildx config per pair. Leave image tags local."""
    for revision in ("before", "after"):
        base = root / revision
        env = {**os.environ, "BUILDX_CONFIG": str(base / "buildx")}
        project = f"check-cmt-{secrets.token_hex(5)}"
        print(revision.title(), file=sys.stderr)
        for i in (13, 15):
            name = f"cmt-{i:03d}"
            dest = base / name
            image = f"{project}-{i}:pack"
            (dest / "compose.yaml").write_text(
                f"services:\n  verifier:\n    build: ./tests\n    image: {image}\n"
            )
            subprocess.run(
                ["docker", "compose", "-p", project, "build", "-q"],
                cwd=dest,
                env=env,
                check=True,
                stdout=sys.stderr,
            )
            b = subprocess.check_output(
                [
                    "docker",
                    "run",
                    "--network=none",
                    "--rm",
                    image,
                    "cat",
                    "/tests/reference.json",
                ],
                env=env,
            )
            observed = json.loads(b)["index"]
            digest = results["tasks"][name][revision]
            print(
                "Expected", i, "observed", observed, "digest", digest, file=sys.stderr
            )
            if revision == "after":
                assert observed == i
                assert (
                    sha256(b).hexdigest() == results["tasks"][name]["reference_sha256"]
                )


def main() -> None:
    if not __debug__:
        raise SystemExit("Checks require Python without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument(
        "--build-pair", action="store_true", help="Build four local Docker images"
    )
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        results = check(args.old.resolve(), args.new.resolve(), root)
        print(json.dumps(results, indent=2, sort_keys=True))
        if args.build_pair:
            probe(root, results)


if __name__ == "__main__":
    main()
