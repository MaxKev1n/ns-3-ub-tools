from __future__ import annotations

from .all_reduce.nhr import build_nhr_schedule
from .all_reduce.recursive_hd import build_ar_rhd_schedule
from .all_reduce.ring import build_ar_ring_schedule
from .schedule import Phase, Schedule


def _renumber_phases(phases: list[Phase]) -> list[Phase]:
    return [
        Phase(
            phase=index,
            stage=phase.stage,
            step=phase.step,
            delta_rank=phase.delta_rank,
            n_blocks=phase.n_blocks,
            delta_block_index=phase.delta_block_index,
            rank_ops=phase.rank_ops,
        )
        for index, phase in enumerate(phases)
    ]


def _reduce_scatter_from_allreduce(schedule: Schedule, *, algo: str) -> Schedule:
    phases = [
        phase
        for phase in schedule.phases
        if phase.stage in {"FoldIn", "ReduceScatter"}
    ]
    return Schedule(
        algo=algo,
        rank_size=schedule.rank_size,
        total_bytes=schedule.total_bytes,
        n_steps=schedule.n_steps,
        block_sizes=schedule.block_sizes,
        tree=schedule.tree,
        block_map=schedule.block_map,
        phases=_renumber_phases(phases),
    )


def build_rs_ring_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _reduce_scatter_from_allreduce(
        build_ar_ring_schedule(rank_size, total_bytes), algo="rs_ring"
    )


def build_rs_nhr_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _reduce_scatter_from_allreduce(
        build_nhr_schedule(rank_size, total_bytes), algo="rs_nhr"
    )


def build_rs_recursive_halving_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _reduce_scatter_from_allreduce(
        build_ar_rhd_schedule(rank_size, total_bytes), algo="rs_recursive_halving"
    )
