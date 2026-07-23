from __future__ import annotations

from .all_reduce.nhr import build_nhr_schedule
from .all_reduce.recursive_hd import build_ar_rhd_schedule
from .all_reduce.ring import build_ar_ring_schedule
from .reduce_scatter import _renumber_phases
from .schedule import Phase, Schedule


def _allgather_from_allreduce(schedule: Schedule, *, algo: str) -> Schedule:
    phases = [
        phase
        for phase in schedule.phases
        if phase.stage in {"AllGather", "FoldOut"}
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


def build_ag_ring_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _allgather_from_allreduce(
        build_ar_ring_schedule(rank_size, total_bytes), algo="ag_ring"
    )


def build_ag_nhr_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _allgather_from_allreduce(
        build_nhr_schedule(rank_size, total_bytes), algo="ag_nhr"
    )


def build_ag_recursive_doubling_schedule(rank_size: int, total_bytes: int) -> Schedule:
    return _allgather_from_allreduce(
        build_ar_rhd_schedule(rank_size, total_bytes), algo="ag_recursive_doubling"
    )
