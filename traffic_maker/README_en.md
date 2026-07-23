[中文](README.md) | **English** | [Tools home](../README_en.md)

# Collective traffic generation

Use `ub_tools.py traffic` from the tools root to generate `traffic.csv`. Traffic generation does not
start ns-3 or select a topology.

## Quick start

```bash
python3 ub_tools.py traffic allreduce \
  --host-count 8 \
  --group-size 8 \
  --data-size 1GB \
  --algorithm ring \
  --group-layout contiguous \
  --output-dir ./case
```

Available subcommands:

```bash
python3 ub_tools.py traffic allreduce --help
python3 ub_tools.py traffic reduce-scatter --help
python3 ub_tools.py traffic allgather --help
python3 ub_tools.py traffic alltoall --help
python3 ub_tools.py traffic alltoallv --help
python3 ub_tools.py traffic convert-simai --help
```

## Common options

| Option | Meaning |
| --- | --- |
| `--host-count` | Total physical nodes; optional with a placement file |
| `--group-size` | Ranks in each communication group; defaults to host count |
| `--data-size` | Complete collective data object processed by each rank |
| `--algorithm` | Schedule used for the selected collective |
| `--phase-delay` | Delay between dependent phases; defaults to `0ns` |
| `--output-dir` | Case directory that receives `traffic.csv` |

Data sizes accept `B`, `KB`, `MB`, and `GB` with binary multipliers. An existing `traffic.csv` is not
overwritten by default.

## Algorithms

| Collective | `--algorithm` |
| --- | --- |
| AllReduce | `ring`, `nhr`, `recursive-halving-doubling` |
| ReduceScatter | `ring`, `nhr`, `recursive-halving` |
| AllGather | `ring`, `nhr`, `recursive-doubling` |
| AllToAll | `pairwise`, `scatter` |
| AllToAllV | `pairwise` |

AllToAll `scatter` accepts `--peers-per-phase K`. It groups existing pairwise transfers into fewer
phases without changing destinations or total bytes, and requires `1 <= K < group-size`.

## Rank placement

Use `--group-layout contiguous` or `--group-layout interleaved` for automatic placement. For explicit
placement, provide a CSV file:

```csv
groupId,rankId,nodeId
0,0,17
0,1,9
1,0,3
1,1,12
```

```bash
python3 ub_tools.py traffic allreduce \
  --data-size 1MB \
  --algorithm nhr \
  --placement-file placement.csv \
  --output-dir ./case
```

`--group-layout` and `--placement-file` are mutually exclusive.

## AllToAllV

AllToAllV supports three byte distributions:

```text
matrix   read an N x N byte matrix; --data-size is not used
uniform  distribute --data-size deterministically across destination ranks
random   distribute --data-size with a fixed --seed
```

```bash
python3 ub_tools.py traffic alltoallv \
  --host-count 4 \
  --algorithm pairwise \
  --distribution matrix \
  --traffic-matrix matrix.csv \
  --output-dir ./case
```

Local diagonal copies are omitted by default. Add `--include-local` to keep them; a single-rank
AllToAllV requires this option.

## SimAI conversion

An existing SimAI MockNCCL flow can be converted without selecting a new collective algorithm:

```bash
python3 ub_tools.py traffic convert-simai flows.jsonl \
  --output ./case/traffic.csv \
  --rank-map rank_map.csv \
  --host-count 8
```

## Migrating existing traffic

An existing `traffic.csv` remains valid for both structured and CSV cases and does not need conversion.
Map a `build_traffic.py` command to the unified entry point as follows:

| Existing setting | Unified CLI |
| --- | --- |
| Collective type | `traffic allreduce`, `reduce-scatter`, `allgather`, `alltoall`, or `alltoallv` |
| Algorithm name | `--algorithm` |
| Rank or node count | `--host-count` and `--group-size` |
| Data amount | `--data-size`, the complete object per rank |
| Rank order | `--group-layout` or `--placement-file` |
| Output location | `--output-dir` |

Existing run logs can be parsed with `ub_tools.py trace parse`; traffic does not need to be regenerated.

## Next steps and compatibility

```bash
python3 ub_tools.py case check ./case
python3 ub_tools.py trace parse ./case --output-dir ./analysis
```

`build_traffic.py`, `all2allv_maker.py`, and `simai_flow_to_traffic.py` remain executable. Use their
original commands when their specific arguments or output directory layout is required.
