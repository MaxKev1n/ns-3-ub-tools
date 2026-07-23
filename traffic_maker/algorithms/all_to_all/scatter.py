from __future__ import annotations

from typing import List

from ..schedule import Phase, Schedule
from .pairwise import build_a2a_pairwise_schedule


def build_a2a_scatter_schedule(
    rank_size: int,
    total_bytes: int,
    *,
    peers_per_phase: int = 1,
    preserve_total_bytes: bool = True,
) -> Schedule:
    if not 1 <= peers_per_phase < rank_size:
        raise ValueError("peers-per-phase must satisfy 1 <= K < group-size")

    pairwise = build_a2a_pairwise_schedule(
        rank_size, total_bytes, preserve_total_bytes=preserve_total_bytes
    )
    phases: List[Phase] = []
    for phase_id, start in enumerate(range(0, len(pairwise.phases), peers_per_phase)):
        source_phases = pairwise.phases[start : start + peers_per_phase]
        phases.append(
            Phase(
                phase=phase_id,
                stage="All2AllScatter",
                step=phase_id,
                delta_rank=None,
                n_blocks=len(source_phases),
                delta_block_index=None,
                rank_ops=[operation for phase in source_phases for operation in phase.rank_ops],
            )
        )
    return Schedule(
        algo="a2a_scatter",
        rank_size=rank_size,
        total_bytes=total_bytes,
        n_steps=len(phases),
        block_sizes=pairwise.block_sizes,
        phases=phases,
    )
