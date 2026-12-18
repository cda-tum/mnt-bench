"""Build the packaged update from two verified MNTBench_all.zip files."""

from __future__ import annotations

import lzma
import sys
from mmap import ACCESS_READ, mmap
from pathlib import Path
from zipfile import ZipFile

UPDATE = Path(__file__).resolve().parents[1] / "src/mnt/bench/static/files/layouts.xz"


def records(path: Path) -> dict[str, tuple[int, int]]:
    """Find contiguous ZIP records, including local headers and compressed payloads."""
    with ZipFile(path) as archive:
        entries = sorted(archive.infolist(), key=lambda entry: entry.header_offset)
        ends = [entry.header_offset for entry in entries[1:]] + [archive.start_dir]
        return {
            entry.filename: (entry.header_offset, end - entry.header_offset)
            for entry, end in zip(entries, ends, strict=True)
        }


def copy_ranges(original: Path, revised: Path) -> list[tuple[int, int, int]]:
    """Find byte-identical ZIP records, including timestamps and compression differences."""
    old = records(original)
    runs: list[tuple[int, int, int]] = []
    with (
        original.open("rb") as a,
        revised.open("rb") as b,
        mmap(a.fileno(), 0, access=ACCESS_READ) as before,
        mmap(b.fileno(), 0, access=ACCESS_READ) as after,
    ):
        for name, (start, size) in records(revised).items():
            offset, old_size = old.get(name, (0, 0))
            if old_size != size or before[offset : offset + size] != after[start : start + size]:
                continue
            if runs:
                prev, src, length = runs[-1]
                if prev + length == start and src + length == offset:
                    runs[-1] = (prev, src, length + size)
                    continue
            runs.append((start, offset, size))
    return runs


def build_update(original: Path, revised: Path, output: Path = UPDATE) -> None:
    """Store changed bytes literally and copy runs of identical records from the original."""
    runs = copy_ranges(original, revised)

    with revised.open("rb") as source, lzma.open(output, "wb") as update:
        # Include the new central directory as a final literal block.
        for start, offset, length in [*runs, (revised.stat().st_size, 0, 0)]:
            literal = source.read(start - source.tell())
            update.write(f"{len(literal)} {offset} {length}\n".encode("ascii"))
            update.write(literal)
            source.seek(start + length)


if __name__ == "__main__":
    build_update(Path(sys.argv[1]), Path(sys.argv[2]))
