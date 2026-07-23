"""Read-only summaries and validation for prepared ns-3-ub cases."""

from __future__ import annotations

import csv
import json
import struct
from pathlib import Path

from case_topology_loader import load_case_topology
from compressed_routing import read_compressed_routing_artifact
from structured_case import PROTOCOL_VERSION
from topology_source import topology_summary

SUPPORTED_STRUCTURED_VERSIONS = {1, 2, 3, PROTOCOL_VERSION}


def _count_csv_rows(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        next(reader, None)
        return sum(1 for _ in reader)


def _structured_topology_version(path: Path) -> int:
    with path.open(encoding="utf-8") as file:
        first = file.readline().strip().split()
    if len(first) != 2 or first[0] != "NS3_UB_STRUCTURED":
        raise ValueError(
            "structured_topology.txt must start with NS3_UB_STRUCTURED <version>"
        )
    try:
        version = int(first[1])
    except ValueError as error:
        raise ValueError("structured_topology.txt version must be an integer") from error
    if version not in SUPPORTED_STRUCTURED_VERSIONS:
        raise ValueError(f"unsupported structured topology version: {version}")
    return version


def _structured_topology_counts(path: Path) -> dict[str, int]:
    node_count = None
    link_count = None
    with path.open(encoding="utf-8") as file:
        _structured_topology_version(path)
        for line in file:
            fields = line.split()
            if len(fields) == 2 and fields[0] == "NODES":
                node_count = int(fields[1])
            elif len(fields) == 2 and fields[0] == "LINKS":
                link_count = int(fields[1])
                break
    if node_count is None or link_count is None:
        raise ValueError("structured_topology.txt is missing NODES or LINKS counts")
    return {"nodes": node_count, "links": link_count}


def inspect_case(case_path: str | Path) -> dict:
    case = Path(case_path).expanduser().resolve()
    if not case.is_dir():
        raise ValueError(f"case directory does not exist: {case}")
    csv_case = (case / "node.csv").is_file() or (case / "topology.csv").is_file()
    structured_case = any(
        (case / name).is_file()
        for name in ("structured_topology.txt", "compressed_routing.bin", "structured_summary.json")
    )
    structured_required = [
        "structured_topology.txt", "compressed_routing.bin", "structured_summary.json"
    ]
    if structured_case:
        if not (case / "structured_topology.txt").is_file():
            raise ValueError(
                "case is missing required file: structured_topology.txt"
            )
        version = _structured_topology_version(case / "structured_topology.txt")
        required = (
            structured_required
            if version == PROTOCOL_VERSION
            else ["structured_topology.txt"]
        )
        missing = [name for name in required if not (case / name).is_file()]
        if missing:
            raise ValueError(f"case is missing required files: {', '.join(missing)}")
        format_name = "structured"
    elif csv_case:
        required = ["node.csv", "topology.csv"]
        format_name = "csv"
    else:
        raise ValueError("case must contain CSV or structured topology artifacts")

    missing = [name for name in required if not (case / name).is_file()]
    if missing:
        raise ValueError(f"case is missing required files: {', '.join(missing)}")

    graph = load_case_topology(case) if format_name == "csv" else None
    result = {"casePath": str(case), "format": format_name, "files": required}
    if graph is not None:
        result["topology"] = topology_summary(graph)
    else:
        summary_path = case / "structured_summary.json"
        if summary_path.is_file():
            try:
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError(f"cannot read structured_summary.json: {error}") from error
        else:
            summary = {}
        result["structuredVersion"] = _structured_topology_version(
            case / "structured_topology.txt"
        )
        result["summary"] = summary
        result["topology"] = _structured_topology_counts(case / "structured_topology.txt")
    traffic = case / "traffic.csv"
    if traffic.is_file():
        result["trafficTasks"] = _count_csv_rows(traffic)
    return result


def check_case(case_path: str | Path) -> dict:
    result = inspect_case(case_path)
    case = Path(result["casePath"])
    errors: list[str] = []
    if result["format"] == "structured" and result["structuredVersion"] == PROTOCOL_VERSION:
        summary = result["summary"]
        summary_version = summary.get("protocolVersion")
        if summary_version != PROTOCOL_VERSION:
            errors.append(
                f"structured_summary.json protocolVersion must be {PROTOCOL_VERSION}"
            )
        fingerprint = summary.get("cacheKey")
        if not isinstance(fingerprint, str):
            errors.append("structured_summary.json cacheKey is missing")
        else:
            try:
                read_compressed_routing_artifact(
                    (case / "compressed_routing.bin").read_bytes(), fingerprint
                )
            except (OSError, ValueError, struct.error) as error:
                errors.append(f"compressed_routing.bin is invalid: {error}")
    route_table = case / "routing_table.csv"
    if route_table.is_file():
        try:
            _count_csv_rows(route_table)
        except (OSError, csv.Error) as error:
            errors.append(f"routing_table.csv cannot be read: {error}")
    if errors:
        raise ValueError("; ".join(errors))
    result["valid"] = True
    return result
