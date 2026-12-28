#!/usr/bin/env bash
set -euo pipefail

interpreter="$(python -c 'import sys; print(sys.executable)')"
uv build --no-sources --python "$interpreter" --wheel --out-dir "$RUNNER_TEMP/wheels"
uv pip install --python "$interpreter" "$RUNNER_TEMP"/wheels/*.whl
python -c "from mnt.bench import Backend; assert Backend()"
mnt-bench --help
mnt.bench --help
