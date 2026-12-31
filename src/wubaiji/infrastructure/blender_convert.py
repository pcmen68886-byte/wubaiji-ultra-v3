"""Convert ``.blend`` files to GLB with the Blender installed on this computer."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Final

_EXPORT: Final = (
    "import bpy, sys; "
    "bpy.ops.export_scene.gltf(filepath=sys.argv[sys.argv.index('--') + 1], "
    "export_format='GLB', export_apply=True)"
)
_VERSION: Final = re.compile(r"(\d+)\.(\d+)")


def _installed_on_windows() -> list[Path]:
    found: list[Path] = []
    for variable in ("ProgramFiles", "ProgramW6432"):
        if root := os.environ.get(variable):
            found.extend(Path(root, "Blender Foundation").glob("Blender*/blender.exe"))

    def version(path: Path) -> tuple[int, int]:
        match = _VERSION.search(path.parent.name)
        return (int(match[1]), int(match[2])) if match else (0, 0)

    return sorted(found, key=version, reverse=True)


def find_blender(preferred: str = "") -> Path | None:
    """The chosen executable, else ``RAYLIGHT_BLENDER``, the PATH, or the newest installed copy."""
    for candidate in (preferred, os.environ.get("RAYLIGHT_BLENDER", ""), shutil.which("blender") or ""):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return next(iter(_installed_on_windows()), None)


def glb_path_for(source: Path) -> Path:
    """The converted copy sits beside the source so project-relative references keep working."""
    return source.with_name(f"{source.stem}.raylight.glb")


def conversion_arguments(source: Path, target: Path) -> list[str]:
    # Scripts embedded in a downloaded .blend must not run: auto-execution is off before the file loads.
    return [
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        str(source.resolve()),
        "--python-exit-code",
        "1",
        "--python-expr",
        _EXPORT,
        "--",
        str(target.resolve()),
    ]


__all__ = ["conversion_arguments", "find_blender", "glb_path_for"]
