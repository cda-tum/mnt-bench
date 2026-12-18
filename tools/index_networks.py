# /// script
# requires-python = ">=3.10"
# dependencies = ["igraph==1.0.0"]
# ///
"""Index the gate networks in the verified MNT Bench archive, offline."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from igraph import Graph

if TYPE_CHECKING:
    from typing import BinaryIO

INDEX = Path(__file__).resolve().parents[1] / "src/mnt/bench/static/files/layout_dimensions.json"
ONE = ("PI", "PO", "INV", "AND", "OR")
BESTAGON = (*ONE, "NAND", "NOR", "XOR", "XNOR")


def position(node: ET.Element) -> tuple[int, ...]:
    return tuple(int(node.findtext(axis)) for axis in ("x", "y", "z"))


def read_network(source: BinaryIO) -> tuple[Graph, int]:
    """Follow wires to their drivers, retaining gate types, branching and both crossing layers."""
    drivers = {}
    types = []
    edges = []
    rows = set()
    # FGL gates are in topological order. Discard XML as we go (largest file > 2 GB).
    for event, elem in ET.iterparse(source, events=("start", "end")):
        if event == "start" and elem.tag == "gates":
            gates = elem
        if event != "end" or elem.tag != "gate":
            continue
        kind = elem.findtext("type")
        loc = position(elem.find("loc"))
        inputs = [drivers[position(pin)] for pin in elem.findall("incoming/signal")]
        if kind == "BUF":
            (drivers[loc],) = inputs
        else:
            if kind == "PI":
                rows.add(loc[1])
            drivers[loc] = len(types)
            edges.extend((parent, len(types)) for parent in inputs)
            types.append(kind)
        gates.clear()
    return Graph(len(types), edges, directed=True, vertex_attrs={"type": types}), len(rows)


def classify(filename: str, graph: Graph, input_rows: int, variants: dict) -> dict[str, int]:
    """Number isomorphic networks together within each function and gate library."""
    name, library, *_ = filename[:-4].rsplit("_", 2 if filename.endswith("_BEST.fgl") else 6)
    types = graph.vs["type"]
    # The archived router fails equivalence checking against router.v. Some other
    # layouts contain gates outside their declared library (including XOR in ONE).
    if filename == "router_ONE_BEST.fgl" or set(types).difference(ONE if library == "ONE" else BESTAGON):
        return {"excluded": 1}

    networks = variants.setdefault(("xor2" if name == "xor" else name, library), [])
    colors = [BESTAGON.index(kind) for kind in types]
    for candidate, (reference, reference_colors) in enumerate(networks, start=1):
        if graph.isomorphic_bliss(reference, color1=colors, color2=reference_colors):
            number = candidate
            break
    else:
        networks.append((graph, colors))
        number = len(networks)

    result = {"network_id": number, "gate_count": len(types) - types.count("PI") - types.count("PO")}
    if library == "Bestagon":
        result["input_rows"] = input_rows
    return result


def main(archive: Path) -> None:
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    entries = {name: info for row in data for name, info in row.items()}
    variants = {}
    with ZipFile(archive) as layouts:
        if {f.filename: f.file_size for f in layouts.infolist()} != {
            name: info["size_uncompressed"] for name, info in entries.items()
        }:
            msg = "Archive and layout index do not match."
            raise ValueError(msg)
        files = (name for name in entries if name.endswith(".fgl"))
        for name in sorted(files, key=lambda n: ("_exact_" not in n, n)):
            with layouts.open(name) as source:
                graph, rows = read_network(source)
            info = entries[name]
            for key in ("network_id", "gate_count", "input_rows", "excluded"):
                info.pop(key, None)
            # Keep the existing size fields last so generated diffs only add network metadata.
            sizes = {key: info.pop(key) for key in ("size_compressed", "size_uncompressed")}
            info.update(classify(name, graph, rows, variants))
            info.update(sizes)
    INDEX.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
