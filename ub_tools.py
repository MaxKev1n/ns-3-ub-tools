#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from traffic_maker.algorithms.registry import algorithm_names, collective_names
from traffic_maker.simai_flow_to_traffic import convert, read_jsonl, read_rank_map
from traffic_maker.v2 import TrafficRequest, write_traffic


INTERFACE_VERSION = "v2"
TOOLS_VERSION = "2.0.0"


def parse_data_size(value: str) -> int:
    normalized = value.upper()
    match = re.fullmatch(r"([1-9][0-9]*)(B|KB|MB|GB)?", normalized)
    if match is None:
        raise argparse.ArgumentTypeError(
            "data-size must be a positive integer with B, KB, MB, or GB; "
            "for example 1024B, 1KB, 1MB, or 1GB"
        )
    multipliers = {
        "GB": 1024**3,
        "MB": 1024**2,
        "KB": 1024,
        "B": 1,
    }
    return int(match.group(1)) * multipliers.get(match.group(2), 1)


def parse_phase_delay(value: str) -> str:
    if re.fullmatch(r"[0-9]+(?:ns|us|ms|s)", value) is None:
        raise argparse.ArgumentTypeError(
            "phase-delay must include a time unit; for example 0ns, 5us, or 1ms"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare ns-3-ub input artifacts without starting ns-3.",
        epilog="Example: python3 ub_tools.py traffic allreduce --help",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"ns-3-ub-tools interface {INTERFACE_VERSION}; tools {TOOLS_VERSION}",
    )
    commands = parser.add_subparsers(dest="command")
    traffic_parser = commands.add_parser(
        "traffic",
        description="Generate traffic.csv from a collective schedule.",
        epilog="Example: python3 ub_tools.py traffic allreduce --help",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    traffic_parser.set_defaults(_current_parser=traffic_parser)
    collectives = traffic_parser.add_subparsers(dest="collective")

    simai_parser = commands.add_parser(
        "convert-simai",
        description="Convert SimAI flow JSONL into an existing ns-3-ub traffic.csv.",
        epilog=(
            "Example: python3 ub_tools.py convert-simai flows.jsonl "
            "--output ./case/traffic.csv --host-count 8"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    simai_parser.add_argument("input", type=Path, help="input SimAI flow JSONL file")
    simai_parser.add_argument(
        "--output", type=Path, required=True, help="output traffic.csv path"
    )
    simai_parser.add_argument(
        "--rank-map", type=Path, help="CSV mapping simai_rank,ub_node"
    )
    simai_parser.add_argument(
        "--host-count", type=int, help="validate mapped host IDs in 0..host-count-1"
    )
    simai_parser.add_argument(
        "--phase-mode", choices=["level", "flow"], default="level",
        help="group DAG levels or use one phase per flow (default: level)",
    )
    simai_parser.add_argument(
        "--allow-overlap-collectives", action="store_true",
        help="do not serialize successive collectives",
    )
    simai_parser.add_argument("--op-type", default="URMA_WRITE", help="traffic.csv opType")
    simai_parser.add_argument("--priority", type=int, default=7, help="traffic.csv priority")
    simai_parser.add_argument("--delay", default="0ns", help="traffic.csv delay")

    for collective in collective_names():
        algorithms = algorithm_names(collective)
        display_names = {
            "allreduce": "AllReduce",
            "reduce-scatter": "ReduceScatter",
            "allgather": "AllGather",
            "alltoall": "AllToAll",
            "alltoallv": "AllToAllV",
        }
        display_name = display_names[collective]
        if collective == "alltoallv":
            example = (
                "python3 ub_tools.py traffic alltoallv --host-count 8 "
                "--data-size 1GB --algorithm pairwise --distribution uniform "
                "--output-dir ./output"
            )
        else:
            example = (
                f"python3 ub_tools.py traffic {collective} --host-count 8 "
                f"--data-size 1GB --algorithm {next(iter(algorithms))} "
                "--output-dir ./output"
            )
        collective_parser = collectives.add_parser(
            collective,
            description=f"Generate an {display_name} traffic schedule.",
            epilog=f"Example: {example}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        collective_parser.add_argument(
            "--host-count",
            type=int,
            help="total participating physical nodes (required without --placement-file)",
        )
        collective_parser.add_argument(
            "--group-size", type=int, help="ranks per group (default: host-count)"
        )
        collective_parser.add_argument(
            "--data-size",
            type=parse_data_size,
            required=collective != "alltoallv",
            help=(
                f"complete {display_name} data object per rank (B, KB, MB, or GB); "
                "not used with alltoallv matrix distribution"
            ),
        )
        collective_parser.add_argument(
            "--algorithm", choices=algorithms, required=True, help="schedule algorithm"
        )
        placement = collective_parser.add_mutually_exclusive_group()
        placement.add_argument(
            "--group-layout",
            choices=["contiguous", "interleaved"],
            help="automatic physical-node grouping (default: contiguous)",
        )
        placement.add_argument(
            "--placement-file",
            type=Path,
            help="input CSV mapping groupId,rankId,nodeId",
        )
        if collective == "alltoall":
            collective_parser.add_argument(
                "--peers-per-phase",
                type=int,
                help="scatter peers grouped into each phase (default: 1)",
            )
        if collective == "alltoallv":
            collective_parser.add_argument(
                "--distribution",
                choices=["matrix", "uniform", "random"],
                required=True,
                help="byte distribution source",
            )
            collective_parser.add_argument(
                "--traffic-matrix", type=Path, help="CSV file containing an N x N byte matrix"
            )
            collective_parser.add_argument(
                "--seed", type=int, help="deterministic seed for random distribution"
            )
            collective_parser.add_argument(
                "--include-local",
                action="store_true",
                help="keep diagonal local copies (default: omitted)",
            )
        collective_parser.add_argument(
            "--phase-delay",
            type=parse_phase_delay,
            default="0ns",
            help="delay after a dependent phase (default: 0ns)",
        )
        collective_parser.add_argument(
            "--output-dir", type=Path, required=True, help="output directory for traffic.csv"
        )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command is None:
        parser.print_help(file=sys.stderr)
        return 2
    if args.command == "convert-simai":
        try:
            if args.host_count is not None and args.host_count <= 0:
                raise ValueError("host-count must be positive")
            flows = read_jsonl(args.input)
            stats = convert(
                flows=flows,
                output_path=args.output,
                rank_map=read_rank_map(args.rank_map),
                host_count=args.host_count,
                phase_mode=args.phase_mode,
                sequential_collectives=not args.allow_overlap_collectives,
                op_type=args.op_type,
                priority=args.priority,
                delay=args.delay,
            )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            parser.error(str(error))
        print(
            f"traffic.csv written: {args.output} tasks={stats['tasks']} "
            f"phases={stats['phases']} collectives={stats['collectives']} "
            f"total_bytes={stats['total_bytes']}"
        )
        return 0
    if args.collective is None:
        args._current_parser.print_help(file=sys.stderr)
        return 2
    request = TrafficRequest(
        collective=args.collective,
        host_count=args.host_count,
        group_size=args.group_size,
        data_size=args.data_size,
        algorithm=args.algorithm,
        group_layout=args.group_layout,
        placement_file=args.placement_file,
        peers_per_phase=getattr(args, "peers_per_phase", None),
        distribution=getattr(args, "distribution", None),
        traffic_matrix=getattr(args, "traffic_matrix", None),
        seed=getattr(args, "seed", None),
        include_local=getattr(args, "include_local", False),
        phase_delay=args.phase_delay,
        output_dir=args.output_dir,
    )
    try:
        output_path = write_traffic(request)
    except ValueError as error:
        parser.error(str(error))
    print(f"traffic.csv written to: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
