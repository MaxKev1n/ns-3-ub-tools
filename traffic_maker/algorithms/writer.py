from __future__ import annotations

import csv
from pathlib import Path
from typing import Sequence

from .schedule import Schedule


TRAFFIC_HEADER = [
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


def write_schedule_csv(
    output_path: Path,
    rank_groups: Sequence[Sequence[int]],
    schedule: Schedule,
    *,
    phase_delay: str = "0ns",
    include_inactive: bool = False,
    include_local: bool = False,
    delay_first_phase: bool = False,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(TRAFFIC_HEADER)
        task_id = 0
        phase_id = 0
        for node_ids_by_rank in rank_groups:
            for group_phase_id, phase in enumerate(schedule.phases):
                dependency = "" if group_phase_id == 0 else str(phase_id - 1)
                delay = phase_delay if dependency or delay_first_phase else "0ns"
                for operation in phase.rank_ops:
                    if operation.send_to < 0:
                        if include_local:
                            destination = node_ids_by_rank[operation.rank]
                        elif include_inactive:
                            destination = node_ids_by_rank[operation.send_to]
                        else:
                            continue
                    else:
                        destination = node_ids_by_rank[operation.send_to]
                    writer.writerow(
                        [
                            task_id,
                            node_ids_by_rank[operation.rank],
                            destination,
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
