[![PyPI](https://img.shields.io/pypi/v/mnt.bench?logo=pypi&style=flat-square)](https://pypi.org/project/mnt.bench/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg?style=flat-square)](https://opensource.org/licenses/MIT)
[![CI](https://img.shields.io/github/actions/workflow/status/cda-tum/mnt-bench/coverage.yml?branch=main&style=flat-square&logo=github&label=coverage)](https://github.com/cda-tum/mnt-bench/actions/workflows/coverage.yml)
[![Python](https://img.shields.io/github/actions/workflow/status/cda-tum/mnt-bench/deploy.yml?branch=main&style=flat-square&logo=github&label=python)](https://github.com/cda-tum/mnt-bench/actions/workflows/deploy.yml)
[![codecov](https://img.shields.io/codecov/c/github/cda-tum/mnt-bench?style=flat-square&logo=codecov)](https://codecov.io/gh/cda-tum/mnt-bench)

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/cda-tum/mnt-bench/main/img/mnt_light.svg" width="60%">
  <img src="https://raw.githubusercontent.com/cda-tum/mnt-bench/main/img/mnt_dark.svg" width="60%" alt="Munich Nanotech Toolkit logo">
</picture>
</p>

# MNT Bench

[Explore the library](https://www.cda.cit.tum.de/mntbench/) · [Library guide](https://www.cda.cit.tum.de/mntbench/description) · [DATE 2024 paper](https://www.cda.cit.tum.de/files/eda/2024_date_mnt_bench_benchmarking_software_and_layout_libraries_for_fcn.pdf)

MNT Bench provides Verilog networks and gate-level layouts for field-coupled nanocomputing.
This checkout covers 44 circuits from Trindade16, Fontes18, ISCAS85 and EPFL, with 960 layouts
for QCA ONE and Bestagon. The complete archive also contains 93 IWLS93 networks without layouts.

## Compare and download

1. Select circuits, a gate library and a clocking scheme. To compare algorithms on the same network,
   use the same circuit entry. The two XOR entries use different Verilog networks.
2. Open **Metrics** to compare gates, wires, critical path and throughput. Select a layout to see
   individual connections on grids up to 10,000 tiles or a grouped overview on larger grids.
3. Choose **Download ZIP** for all matching files or **Export table** for CSV, Excel or JSON Lines.

For equivalence checks, see **Library guide → Matching layout ports to Verilog** in the viewer.
The critical path counts gates, wires and terminals. Throughput measures results per clock cycle.

## Run the published viewer

Use [uv](https://docs.astral.sh/uv/getting-started/installation/) to try the viewer without installing it permanently.
The hosted viewer and PyPI release can have a different catalogue from this checkout.

```console
uvx --python 3.13 --from mnt.bench mnt-bench
```

For repeated use, install with `uv tool install --python 3.13 mnt.bench`.
Alternatively, run `python -m pip install mnt.bench` in a virtual environment.
Start the viewer with `mnt-bench`. It supports Python 3.10–3.14.

On first use, allow the viewer to download the library (about 1.8 GB) to `~/.mntbench`.
Open <http://127.0.0.1:5001/mntbench/>. Press Ctrl+C to stop the server.

For offline use with this checkout, place `MNTBench_repaired.zip` in a directory and run
`mnt-bench --target-location /path/to/directory`. The viewer checks the SHA-256 digest.
A complete browser download named `MNTBench_all.zip` also works if it matches this digest.

See [Contributing](https://github.com/cda-tum/mnt-bench/blob/main/CONTRIBUTING.md) to run tests or rebuild the layout index.
