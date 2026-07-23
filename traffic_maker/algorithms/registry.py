from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .all_reduce.nhr import build_nhr_schedule
from .all_reduce.recursive_hd import build_ar_rhd_schedule
from .all_reduce.ring import build_ar_ring_schedule
from .all_to_all.pairwise import build_a2a_pairwise_schedule
from .all_to_all.scatter import build_a2a_scatter_schedule
from .schedule import Schedule


ScheduleBuilder = Callable[..., Schedule]


@dataclass(frozen=True)
class AlgorithmSpec:
    collective: str
    name: str
    legacy_name: str
    builder: ScheduleBuilder
    legacy_options: tuple[tuple[str, object], ...] = ()


ALGORITHM_REGISTRY = (
    AlgorithmSpec("allreduce", "ring", "ar_ring", build_ar_ring_schedule),
    AlgorithmSpec("allreduce", "nhr", "ar_nhr", build_nhr_schedule),
    AlgorithmSpec(
        "allreduce",
        "recursive-halving-doubling",
        "ar_rhd",
        build_ar_rhd_schedule,
    ),
    AlgorithmSpec(
        "alltoall",
        "pairwise",
        "a2a_pairwise",
        build_a2a_pairwise_schedule,
        (("preserve_total_bytes", False),),
    ),
    AlgorithmSpec(
        "alltoall",
        "scatter",
        "a2a_scatter",
        build_a2a_scatter_schedule,
        (("preserve_total_bytes", False),),
    ),
)


def collective_names() -> tuple[str, ...]:
    return tuple(dict.fromkeys(entry.collective for entry in ALGORITHM_REGISTRY))


def algorithm_names(collective: str) -> tuple[str, ...]:
    return tuple(entry.name for entry in ALGORITHM_REGISTRY if entry.collective == collective)


def legacy_algorithm_names() -> tuple[str, ...]:
    return tuple(entry.legacy_name for entry in ALGORITHM_REGISTRY)


def get_algorithm(collective: str, name: str) -> AlgorithmSpec:
    for entry in ALGORITHM_REGISTRY:
        if entry.collective == collective and entry.name == name:
            return entry
    raise KeyError((collective, name))


def get_legacy_algorithm(name: str) -> AlgorithmSpec:
    for entry in ALGORITHM_REGISTRY:
        if entry.legacy_name == name:
            return entry
    raise KeyError(name)
