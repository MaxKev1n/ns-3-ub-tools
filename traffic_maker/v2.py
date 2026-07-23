from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .algorithms.all_reduce.ring import build_ar_ring_schedule
from .algorithms.schedule import Schedule


ScheduleBuilder = Callable[[int, int], Schedule]


COLLECTIVE_REGISTRY: dict[str, dict[str, ScheduleBuilder]] = {
    "allreduce": {"ring": build_ar_ring_schedule},
}


@dataclass(frozen=True)
class TrafficRequest:
    collective: str
    host_count: int
    data_size: int
    algorithm: str
    output_dir: Path
    group_size: int | None = None
    group_layout: str = "contiguous"
    phase_delay: str = "0ns"


def write_traffic(request: TrafficRequest) -> Path:
    if request.host_count <= 0:
        raise ValueError("host-count must be positive")
    if request.group_size is not None and request.group_size <= 0:
        raise ValueError("group-size must be positive")
    if request.data_size <= 0:
        raise ValueError("data-size must be positive")
    if request.group_layout != "contiguous":
        raise ValueError("group-layout must be contiguous")

    group_size = request.host_count if request.group_size is None else request.group_size
    if request.host_count % group_size != 0:
        raise ValueError(
            "host-count must be divisible by group-size; "
            f"choose a group-size that divides {request.host_count}"
        )
    output_path = request.output_dir / "traffic.csv"
    if output_path.exists():
        raise ValueError(
            f"traffic.csv already exists at {output_path}; choose an empty output-dir"
        )

    rank_groups = [
        list(range(group_start, group_start + group_size))
        for group_start in range(0, request.host_count, group_size)
    ]
    schedule = COLLECTIVE_REGISTRY[request.collective][request.algorithm](
        group_size, request.data_size
    )

    request.output_dir.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(
            [
                "taskId",
                "sourceNodeId",
                "destNodeId",
                "dataSize(Byte)",
                "opType",
                "priority",
                "delay",
                "phaseId",
                "dependOnPhases",
            ]
        )
        task_id = 0
        phase_id = 0
        for node_ids_by_rank in rank_groups:
            for group_phase_id, phase in enumerate(schedule.phases):
                dependency = "" if group_phase_id == 0 else str(phase_id - 1)
                delay = request.phase_delay if dependency else "0ns"
                for operation in phase.rank_ops:
                    writer.writerow(
                        [
                            task_id,
                            node_ids_by_rank[operation.rank],
                            node_ids_by_rank[operation.send_to],
                            operation.tx_bytes,
                            "URMA_WRITE",
                            7,
                            delay,
                            phase_id,
                            dependency,
                        ]
                    )
                    task_id += 1
                phase_id += 1
    return output_path
