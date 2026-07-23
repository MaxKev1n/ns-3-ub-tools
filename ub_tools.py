#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from traffic_maker.v2 import COLLECTIVE_REGISTRY, TrafficRequest, write_traffic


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

    for collective, algorithms in COLLECTIVE_REGISTRY.items():
        collective_parser = collectives.add_parser(
            collective,
            description="Generate an AllReduce traffic schedule.",
            epilog=(
                "Example: python3 ub_tools.py traffic allreduce --host-count 8 "
                "--data-size 1GB --algorithm ring --output-dir ./output"
            ),
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        collective_parser.add_argument(
            "--host-count", type=int, required=True, help="total participating physical nodes"
        )
        collective_parser.add_argument(
            "--group-size", type=int, help="ranks per group (default: host-count)"
        )
        collective_parser.add_argument(
            "--data-size",
            type=parse_data_size,
            required=True,
            help="complete AllReduce data object (B, KB, MB, or GB)",
        )
        collective_parser.add_argument(
            "--algorithm", choices=algorithms, required=True, help="schedule algorithm"
        )
        collective_parser.add_argument(
            "--group-layout",
            choices=["contiguous"],
            default="contiguous",
            help="automatic physical-node grouping (default: contiguous)",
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
