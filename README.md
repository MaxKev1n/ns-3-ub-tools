# ns-3-ub-tools

This submodule provides the **Python toolchain** for `scratch/` cases:
- Generate topology and transport configuration CSVs.
- Generate workload definitions (`traffic.csv`).
- Visualize topologies.
- Post-process `runlog/` into summary CSVs.

## Components

### Topology
- `structured_case.py` — compiles a `NetworkSimulationGraph`, automatically discovers and verifies
  repeated structure, caches the result, and prepares a reusable `structured_topology.txt` in the
  simulation case directory. When verified structures completely and safely compose, the
  default shortest-path compiler emits compact coordinate/group topology rules without building
  per-destination DAGs or a baseline table. Other graphs use destination DAGs for exact/range rules
  and any necessary table fallback. It does not start ns-3 and does not write topology or routing CSV
  files unless diagnostic export is requested.
- `prepare_structured_case.py` — loads a Python builder or JSON/YAML topology and prepares the case
  directory. Simulation execution remains the responsibility of `scratch/run_structured_topo_case.py`
  in the parent repository.
- `structured_topology.py` — optional JSON/YAML adapter that expands `nodeGroups`,
  `groupConnections`, `layeredConnections`, and `explicitConnections` into the same
  `NetworkSimulationGraph` path. It does not provide a separate recognizer or routing compiler.
- `net_sim_builder.py` — generates the following files under `./output/<timestamp>/` by default:
	- `node.csv`
	- `topology.csv`
	- `routing_table.csv` (written by `gen_compressed_route_table()` or `gen_route_table()` when `write_file=True`, which is the default)
		- `routing_port_groups.csv`, `routing_rules.csv`, `routing_rule_ranges.csv`, and `routing_topology_rules.csv` (written by `gen_structured_route_config()` for verified rule or mixed routing)
	- `transport_channel.csv` (optional; only built for explicit precomputed TP generation)

	Default generation order as used in the example scripts: call `build_graph_config()` → `gen_compressed_route_table()` → `write_config(include_transport=False)`.
	For automatic structure discovery, call `build_graph_config()` → `gen_structured_route_config(routing_mode="mixed")` → `write_config(include_transport=False)`. Use `routing_mode="rule"` only when incomplete rule coverage should be an error; `routing_mode="table"` keeps every lookup in `routing_table.csv`.
	Use `gen_route_table()` → `config_transport_channel()` → `write_config(include_transport=True)` only when exact per-destination route rows and precomputed `transport_channel.csv` are explicitly required. For large two-layer Clos cases, `gen_2layer_clos_compressed_route_table(host_num, leaf_sw_num)` is an optional specialized path. Both compressed paths emit range-compressed `routing_table.csv` rows and require on-demand TP creation instead of precomputing host-pair paths and `transport_channel.csv`.
- `case_topology_loader.py` — loads an existing custom case without renumbering physical ports. `load_case_topology(case_dir)` reads the case's `node.csv` and `topology.csv`; `load_topology_files(node_path, topology_path)` supports separately located files. Explicit unused ports and parallel physical links are preserved. `load_case_route_lookups()` can optionally stream only a bounded lookup set from a large route table.
- Automatic discovery currently verifies one-dimensional FullMesh; Ring, Mesh, Torus, and N-dimensional
  Dimension FullMesh as dimension networks; direct-switch networks; two-level switch networks,
  including independent multi-plane networks and planes with local plus shared upper switches;
  classic Dragonfly; pair-design incidence networks such as Balanced Sparse Tree; and switch port
  extensions. Classic Dragonfly means equal-size router cliques, one logical global router pair between
  every pair of groups, uniform global degree, and uniform single-router host attachment.
  Candidate discovery uses the simplified adjacency graph; adoption always returns to the physical-link
  view to verify endpoint ports, parallel links, and complete link ownership.
- `../structured_topo_example.py` — minimal NetworkX builder for the prepared structured path.
- `examples/structured_2devices.yaml` — minimal declarative input for the same prepared path.
- `user_topo_example.py`, `user_topo_2layer_clos.py`, `user_topo_4x4_2DFM.py` — CSV-generating topology examples that drive `net_sim_builder.py`.
- `topo_plot.py` — reads `node.csv` + `topology.csv` from the input directory and writes:
	- `network_topology.png` (always)
	- `network_topology.pdf` (optional via `--pdf`)

### Traffic generation
The `traffic_maker/build_traffic.py` tool  [（README）](./traffic_maker/README.md) can generate traffic patterns corresponding to common HCCL collective operators (for example, AllReduce and All-to-All), which makes it straightforward to simulate typical HCCL workloads.

- `traffic_maker/build_traffic.py` — writes a timestamped folder under `./output/` (or `--output-dir`), containing:
  - `traffic.csv`
- `traffic_maker/all2allv_maker.py` — writes to `output/<timestamp>/` by default:
  - `traffic.csv`
  - `traffic_matrix.png`
  - `traffic_matrix.csv`
- `traffic_maker/simai_flow_to_traffic.py` — converts SimAI MockNCCL flow exports into ns-3-ub `traffic.csv`. See [SimAI flow workflow](./traffic_maker/SIMAI_FLOW_WORKFLOW.md).

The v2 interface supports AllReduce, ReduceScatter, AllGather, AllToAll, and AllToAllV generators:

```bash
python3 ub_tools.py traffic allreduce \
  --host-count 2 \
  --data-size 1MB \
  --algorithm ring \
  --group-layout contiguous \
  --output-dir ./output/ar-ring-v2

python3 ub_tools.py traffic alltoall \
  --host-count 8 \
  --group-size 4 \
  --data-size 1MB \
  --algorithm scatter \
  --peers-per-phase 2 \
  --group-layout interleaved \
  --output-dir ./output/a2a-scatter-v2

python3 ub_tools.py traffic alltoallv \
  --host-count 4 \
  --data-size 1KB \
  --algorithm pairwise \
  --distribution uniform \
  --output-dir ./output/a2av-uniform-v2
```

`--data-size` is the complete collective data object per rank and accepts a positive integer with
`B`, `KB`, `MB`, or `GB` (binary multipliers). Automatic groups can be `contiguous` or `interleaved`.
For explicit placement, omit `--group-layout` and provide a CSV file:

```csv
groupId,rankId,nodeId
0,0,17
0,1,9
```

Existing SimAI flow exports use a separate conversion command. It imports the flow DAG and does not
select a new collective algorithm:

```bash
python3 ub_tools.py traffic convert-simai /tmp/simai_flows.jsonl \
  --output ./case/traffic.csv --rank-map /tmp/rank_map.csv --host-count 8
```

The command refuses to replace an existing `traffic.csv`; add `--overwrite` only when replacement is
intentional.

Topology sources use one normalized graph path for validation, preparation, and plotting:

```bash
python3 ub_tools.py topology check examples/structured_2devices.yaml
python3 ub_tools.py topology build examples/structured_2devices.yaml \
  --output-dir ./case --route-generation mixed
python3 ub_tools.py topology plot examples/structured_2devices.yaml \
  --output ./case/topology.png
```

The source can also be `path.py` (which calls `build_topology()`), `path.py:function`, or a directory
containing `node.csv` and `topology.csv`. Add `--case-format csv` when an explicit CSV case is needed;
structured output is the default. Build and plot commands refuse to replace their output files.
`topology check` and `topology plot` do not prepare or start ns-3.

Prepared cases can be inspected without running the simulator:

```bash
python3 ub_tools.py case show ./case
python3 ub_tools.py case check ./case --json
```

`case show` can summarize topology artifacts before a case is complete. `case check` verifies a
runnable directory: every case needs `network_attribute.txt` and `traffic.csv`; CSV cases also need
`routing_table.csv`, and optional routing rule files must be supplied in valid groups.

After a simulation run, parse its `runlog/` explicitly into a separate analysis directory:

```bash
python3 ub_tools.py trace parse ./case --output-dir ./analysis
```

This writes `task_statistics.csv` and `throughput.csv`; existing outputs require `--overwrite`.

```bash
python3 ub_tools.py traffic allreduce \
  --data-size 1MB \
  --algorithm nhr \
  --placement-file placement.csv \
  --output-dir ./output/ar-nhr-v2
```

`--peers-per-phase` is valid only for AllToAll `scatter`. It groups existing pairwise transfers into
fewer phases without changing their destinations or byte counts. The legacy
`traffic_maker/build_traffic.py` command remains an independent v1 script with its original options,
default timestamped output directory, and algorithm names; `ub_tools.py` does not proxy it or accept
the legacy short options.

### Trace analysis
- `trace_analysis/parse_trace.py` — runs the two scripts below using the current Python interpreter.
- `trace_analysis/task_statistics.py` — reads `runlog/TaskTrace_node_*.tr` and `runlog/PacketTrace_node_*.tr` plus the case `traffic.csv`, and writes:
  - `output/task_statistics.csv` (or `test/task_statistics.csv` when the optional flag is `true`)
- `trace_analysis/cal_throughput.py` — reads `runlog/PortTrace_node_*_port_*.tr` and writes:
  - `output/throughput.csv` (or `test/throughput.csv` when the optional flag is `true`)

## Installation

Prerequisite: Python 3.11+.

Install third-party dependencies with `uv` and the requirements file:

```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

Dependencies (for reference): pandas, numpy, matplotlib, seaborn, networkx, PyYAML.

## Usage

### Prepare and run a structure-aware topology

The primary path is a Python function that returns `NetworkSimulationGraph`. The class is a NetworkX
`Graph`, so normal NetworkX graph construction and algorithms can be used before adding the physical
nodes and links. The parent repository includes `scratch/structured_topo_example.py`, which composes
an internal four-device FullMesh with a two-switch external network and exposes `build_topology()`.
Use that checked-in builder as the minimal working example instead of duplicating it here.

Prepare the simulation directory from the repository root with the unified v2 entry point:

```bash
python3 scratch/ns-3-ub-tools/ub_tools.py topology build \
  scratch/structured_topo_example.py \
  --output-dir path/to/case
```

The command writes `structured_topology.txt`, `compressed_routing.bin`, and
`structured_summary.json` and then exits. The case
directory also supplies `network_attribute.txt`, `traffic.csv`, and an optional
`transport_channel.csv`. Its `node.csv`, `topology.csv`, and `routing_table.csv` are not read in this
mode. `--route-generation full|structured|mixed` selects how the offline compiler obtains route
candidates. The default `mixed` strategy uses verified structure where possible and derives the
remaining candidates from the physical graph. `full` derives every candidate from the graph for
compatibility and validation. `structured` requires complete verified structure coverage.
`prepare_structured_case.py` remains available as the earlier structured-development adapter, but it
is not the v2 user entry point.

Run the prepared directory independently:

```bash
python3 scratch/run_structured_topo_case.py \
  --case-path path/to/case \
  --route-runtime-mode compressed-table-lookup
```

`--route-runtime-mode` selects only how C++ obtains an already-defined candidate set:

- `compressed-table-lookup` loads `compressed_routing.bin` and performs a direct indexed lookup. It
  is the default and works with every route-generation strategy.
- `structured-rule-compute` evaluates the verified rules in `structured_topology.txt` at runtime. It
  avoids the complete route matrix, but requires a `structured` or `mixed` prepared case with usable
  rules.

Both modes feed the same existing `GetOutPort()` selector. HASH, round-robin, adaptive routing,
packet spray, and the one-detour rule are unchanged.

Prepared protocol versions 1-3 remain runnable without `compressed_routing.bin`; C++ uses the
table/rules embedded in `structured_topology.txt`. Newly prepared version 4 cases enforce the
selected runtime artifact and reject a missing or mismatched binary.

With the default `nx.all_shortest_paths`, a fully verified safe composition uses topology rules:
physical node IDs are mapped to structure coordinates or switch groups, and the runtime derives legal
next-hop ports from those rules plus the authoritative physical links. No destination lookup is
expanded during compilation. If the topology is only partly recognized, `mixed` derives the remaining
lookups one destination DAG at a time, groups repeated candidates into exact/range rules, and keeps
table entries only where required. It never enumerates all shortest paths or builds a complete
validation table. Passing `--path-finder` (or `path_finding_algo=`) defines custom routing semantics,
so that path keeps complete baseline verification and content caching.

Normal preparation does not build a second complete route baseline for validation. Add
`--verify-routes` to perform that exhaustive comparison. The compiler uses a content-addressed
cache. Add `--no-cache` to force analysis, or
`--export-csv=path/to/output` to write the exact installed nodes, links, table entries, port groups,
exact/range rules, and any declarative group-to-node mapping as diagnostic CSV files. Export is never
read back by the runner.

The prepare command also accepts a `.json`, `.yaml`, or `.yml` file. Declarative input is only a convenience
adapter; Python and declarative inputs share the same physical graph, structure verification, routing
compiler, cache, and simulator protocol.

The declarative format has four connection building blocks:

- `nodeGroups`: node type, count, optional `portCount`, and physical node delays.
- `groupConnections`: `fullMesh`, `allToAll`, `oneToOne`, `line`, or `ring` within/between groups.
- `layeredConnections`: ordered layer indexes connected across `shared` or `separate` planes.
- `explicitConnections`: one link with both `group + index + port` endpoints stated exactly.

All batch connections accept `parallelLinks`; endpoint `ports: [first, last]` limits allocation to an
inclusive range. Explicit connections reserve their ports first. Batch connections then take the
lowest free port in their range. A duplicate port, an exhausted range, a bad group/index, or a
`portCount` smaller than a used port is rejected before ns-3 starts.

```yaml
version: 1
defaults:
  node:
    allocationDelay: 1ns
    forwardDelay: 0ns
  link:
    bandwidth: 400Gbps
    delay: 20ns

nodeGroups:
  - {name: device, type: device, count: 8, portCount: 8}
  - {name: lower, type: switch, count: 8, portCount: 8}
  - {name: upper, type: switch, count: 4, portCount: 8}

groupConnections:
  - pattern: oneToOne
    endpoints:
      - {group: device, ports: [0, 0]}
      - {group: lower, ports: [0, 0]}

layeredConnections:
  - planeCount: 2
    planeMode: separate
    layers:
      - {group: lower, ports: [1, 7]}
      - {group: upper, ports: [0, 7]}
    connections:
      - {betweenLayers: [0, 1], pattern: allToAll}
```

Group names and declaration order only identify input nodes. Structure discovery does not treat them,
generated node IDs, or port ranges as routing evidence.

Simulator arguments belong to the run step and go after `--`:

```bash
python3 scratch/run_structured_topo_case.py \
  --case-path path/to/prepared-case \
  -- --stop-ms=1
```

Existing CSV cases remain independently runnable with `ub-quick-example --case-path=...`.

### Trace analysis
Run the parser on a case directory. It expects `runlog/` and a case-level `traffic.csv`, and writes results into `output/` by default.

```bash
python3 trace_analysis/parse_trace.py <case_dir> [true|false]
```

This invokes `task_statistics.py` and `cal_throughput.py` using the same Python interpreter.

### Topology visualization
```bash
python3 topo_plot.py -i <case_dir>
```

### Topology examples
```bash
python3 user_topo_example.py
```

---

## Related Documentation

| Document | Description |
|----------|-------------|
| [../../README.md](../../README.md) | Project overview and features |
| [../../QUICK_START.md](../../QUICK_START.md) | Quick start guide with examples |
| [../README.md](../README.md) | Scenario configuration file specifications |

---
