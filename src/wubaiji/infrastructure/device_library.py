"""Built-in stage luminaires and video projectors shipped in ``resources/engine3d``."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

import msgspec

from wubaiji.domain.fixtures import FixtureProfile
from wubaiji.infrastructure.native_adapters import resolve_engine3d_resource_root

_LOG = logging.getLogger(__name__)


class ProjectorModel(msgspec.Struct, frozen=True):
    id: str
    name: str
    lumens: int
    aspect: float
    body_mm: tuple[int, int, int]  # width, height, length
    throw_ratio: float


class _Luminaires(msgspec.Struct):
    profiles: tuple[FixtureProfile, ...]


class _Projectors(msgspec.Struct):
    projectors: tuple[ProjectorModel, ...]


def _read[T](name: str, kind: type[T]) -> T | None:
    path = Path(resolve_engine3d_resource_root()) / "resources" / "engine3d" / name
    try:
        return msgspec.json.decode(path.read_bytes(), type=kind)
    except (OSError, msgspec.DecodeError) as exc:
        _LOG.warning("Could not load the device library %s: %s", name, exc)
        return None


@lru_cache(maxsize=1)
def stage_profiles() -> dict[str, FixtureProfile]:
    data = _read("stage-fixtures.json", _Luminaires)
    return {p.id: p for p in data.profiles} if data else {}


@lru_cache(maxsize=1)
def projector_models() -> dict[str, ProjectorModel]:
    data = _read("projectors.json", _Projectors)
    return {p.id: p for p in data.projectors} if data else {}


__all__ = ["ProjectorModel", "projector_models", "stage_profiles"]
