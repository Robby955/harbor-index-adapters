# CMT verifier cache check

After Harbor [sets archive timestamps to zero](https://github.com/harbor-framework/harbor/blob/3fec2719c2e0e4270e55d771df5898557eeba9c0/src/harbor/publisher/publisher.py#L142-L160), tasks 013 and 015 each had a 105-byte `tests/reference.json` with different contents. Building them in order exposed [Harbor #3827](https://github.com/harbor-framework/harbor/issues/3827). The second verifier image contained the first task's reference. This check reads the reference directly from each image.

| Image built | Original [7dc1f28](https://github.com/Robby955/harbor-datasets/tree/7dc1f2873e7525b541101d989d5003f90a6ae524/datasets/cmt-benchmark) | Revised [#375](https://github.com/harbor-framework/harbor-datasets/pull/375) |
| --- | ---: | ---: |
| `cmt-013` | 13 | 13 |
| `cmt-015` | 13 | 15 |

[Observed output](observed.txt) includes the Harbor task digests. The revision gives each reference a distinct source filename such as `reference-cmt-015.json`. Docker copies that file and renames it to `/tests/reference.json` inside the image.

The [archive audit](checks.json) covers all 50 tasks. The ten shared files under `tests/` now have identical bytes at each common path. All 50 references have distinct names and SHA-256 hashes. Each still matches its own earlier bytes. There are 39 task pairs with equal reference sizes. Only 013 and 015 were used for this two-image test.

## Reproduce

Run from this directory with Git and uv in a clean workspace. The commands fetch the original dataset, the current PR head and Harbor at the measured revision. The script packs and extracts all 100 tasks, checks every digest and verifies that each archive member has mtime zero. No registry publication or inference is involved.

```bash
set -eu
work=$(mktemp -d)
fetch_cmt_tasks() {
  git init -q "$work/$1"
  git -C "$work/$1" remote add origin "$2"
  git -C "$work/$1" config remote.origin.promisor true
  git -C "$work/$1" fetch --depth=1 --filter=blob:none origin "$3"
  git -C "$work/$1" checkout FETCH_HEAD -- datasets/cmt-benchmark
}
fetch_cmt_tasks before https://github.com/Robby955/harbor-datasets.git 7dc1f2873e7525b541101d989d5003f90a6ae524
fetch_cmt_tasks after https://github.com/Robby955/harbor-datasets.git cc5795a6e5967e0ffae333a3df2097e0b111d23e
git init -q "$work/harbor"
git -C "$work/harbor" fetch --depth=1 https://github.com/harbor-framework/harbor.git 3fec2719c2e0e4270e55d771df5898557eeba9c0
git -C "$work/harbor" checkout --detach FETCH_HEAD
(cd "$work/harbor" && uv sync --frozen --no-dev --python 3.13)
export HARBOR_TELEMETRY=0
py="$work/harbor/.venv/bin/python"
old="$work/before/datasets/cmt-benchmark"
new="$work/after/datasets/cmt-benchmark"
"$py" -IB pair.py "$old" "$new" > "$work/checks.json"
cmp checks.json "$work/checks.json"
```

A changed PR head can produce different digests. For the optional image check, start Docker with Compose and run the following in the same shell. This builds four local images and leaves them tagged. Affected builders can reuse the earlier file when path, size and timestamp coincide. Cache history and builder versions can change the old result. The script checks both revised images by index and by reference hash.

```bash
"$py" -IB pair.py "$old" "$new" --build-pair > "$work/checks.json"
```
