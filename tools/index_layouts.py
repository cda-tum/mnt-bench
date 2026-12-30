"""Rebuild the packaged measurements and tile maps offline with mnt.pyfiction 0.9."""

import gzip
import json
import shutil
import sys
import tempfile
from math import ceil
from pathlib import Path
from zipfile import ZipFile

from mnt.pyfiction.layouts import cartesian_gate_layout, hexagonal_gate_layout
from mnt.pyfiction.layouts.io import fgl_parsing_error, read_fgl_layout
from mnt.pyfiction.verification import critical_path_length_and_throughput, gate_level_drvs

from mnt.bench.backend import BENCHMARK_ARCHIVE_SHA256, _archive_sha256

PACKAGE = Path(__file__).resolve().parents[1] / "src/mnt/bench"


def preview(layout):
    """Keep individual tiles up to 10,000 tiles, then bin into at most 96 by 96 pixels."""
    width, height = layout.width(), layout.height()
    step = 1 if width * height <= 10_000 else ceil(max(width, height) / 96)
    columns, rows = ceil(width / step), ceil(height / step)
    tiles = bytearray(columns * rows)
    links = [0] * len(tiles) if step == 1 else []
    labels = {}
    # In overviews give terminals and gates priority over wires in the same bin.
    for kind, objects in [(1, layout.wires), (3, layout.gates), (4, layout.pis), (5, layout.pos)]:
        for obj in objects():
            pos = layout.get_tile(obj)
            index = (pos.y // step) * columns + pos.x // step
            tiles[index] = max(tiles[index], 2 if kind == 1 and pos.z else kind)
            if links:
                if kind == 3:
                    for gate in ("and", "or", "inv", "nand", "nor", "xor", "xnor", "maj"):
                        if getattr(layout, "is_" + gate)(obj):
                            labels[index] = gate.upper()
                            break
                # Two 3 by 3 masks distinguish lower links from those touching the upper layer.
                for source in layout.inputs(obj):
                    other = layout.get_tile(source)
                    dx, dy = other.x - pos.x, other.y - pos.y
                    if max(abs(dx), abs(dy)) != 1:
                        msg = "Non-adjacent input in tile preview"
                        raise ValueError(msg)
                    layer = 9 if pos.z or other.z else 0
                    links[index] |= 1 << (layer + (dy + 1) * 3 + dx + 1)
    return {
        "width": columns,
        "height": rows,
        "step": step,
        "hexagonal": isinstance(layout, hexagonal_gate_layout),
        "tiles": list(tiles),
        "links": links,
        "labels": labels,
    }


def measurements(layout):
    _, errors = gate_level_drvs(layout)
    path, cycles = (None, None) if errors else critical_path_length_and_throughput(layout)
    return {
        "clocking": layout.get_clocking_scheme_name(),
        "gates": layout.num_gates(),
        "wires": layout.num_wires(),
        "path": path,
        "cycles": cycles,
        "errors": errors,
    }


def index(archive):
    with ZipFile(archive) as source, tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "layout.fgl"
        for name in sorted(source.namelist()):
            if not name.endswith(".fgl"):
                continue
            with source.open(name) as stream, path.open("wb") as target:
                shutil.copyfileobj(stream, target, 1024 * 1024)
            layout_type = hexagonal_gate_layout if "_Bestagon_" in name else cartesian_gate_layout
            try:
                layout = read_fgl_layout(str(path), layout_type=layout_type)
            except fgl_parsing_error:
                print(f"Cannot read {name}")
                yield name, None, None
                continue
            yield name, measurements(layout), preview(layout)
            del layout


def write_index(records):
    entries, drawings = [], {}
    for name, stats, drawing in records:
        entries.append(f"    {json.dumps(name)}: {json.dumps(stats)}")
        if drawing:
            drawings[name] = drawing
    payload = json.dumps(drawings, separators=(",", ":")).encode()
    (PACKAGE / "layout_previews.json.gz").write_bytes(gzip.compress(payload, mtime=0))
    header = '{"archive_sha256": "' + BENCHMARK_ARCHIVE_SHA256 + '",\n "layouts": {\n'
    (PACKAGE / "static/files/layout_metrics.json").write_text(
        header + ",\n".join(entries) + "\n  }\n}\n", encoding="utf-8"
    )


if __name__ == "__main__":
    archive_path = Path(sys.argv[1])
    if _archive_sha256(archive_path) != BENCHMARK_ARCHIVE_SHA256:
        sys.exit("Unexpected archive checksum")
    write_index(index(archive_path))
