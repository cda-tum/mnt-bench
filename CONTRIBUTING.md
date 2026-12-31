# Working on MNT Bench

## Test a checkout

Run these commands from the repository root with [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.13.5 or newer.

```console
uv venv --python 3.13
uv pip install --python .venv -e ".[coverage]" pytest-playwright
uv run --no-project --python .venv python -m pytest
uv run --no-project --python .venv python -m playwright install chromium
uv run --no-project --python .venv python -m pytest tests/browser_smoke.py
```

Both suites use a small fixture. To exercise the full viewer before the matching release asset is published,
place `MNTBench_repaired.zip` in a local directory and run
`uv run --no-project --python .venv mnt-bench --target-location /path/to/directory`.

## Update the catalogue

Keep the original `MNTBench_all.zip` release asset available for older clients. The empty ZIP in
`static/files` is a package placeholder. The viewer downloads the newest compatible release asset
named `MNTBench_repaired.zip` and checks it against `BENCHMARK_ARCHIVE_SHA256` in
[backend.py](src/mnt/bench/backend.py). Verify the archive independently before changing the pinned digest.

Check member names, uncompressed sizes and grid dimensions against
[layout_dimensions.json](src/mnt/bench/static/files/layout_dimensions.json). Rebuild both the metrics
and previews with [fiction](https://github.com/cda-tum/fiction) on a machine with enough memory to
parse the largest FGL file (2.5 GB before parsing).

```console
uv run --python 3.13 --with mnt.pyfiction==0.9.0 python tools/index_layouts.py /path/to/MNTBench_repaired.zip
```

Check the generated files for missing previews, parsing failures and design-rule errors before publishing.
The viewer reads these files without requiring fiction.

Keep the system trust store, pip and certifi up to date. pip bundles its own certificates.
See the [Python security guidance](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576).
