"""Run one Blender conversion without blocking the interface."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Final

from PySide6.QtCore import QObject, QProcess, QSettings, QTimer, Slot

from wubaiji.infrastructure.blender_convert import conversion_arguments, find_blender, glb_path_for

_SETTING: Final = "tools/blender"
_TIMEOUT_MS: Final = 300_000


def remembered_blender() -> Path | None:
    return find_blender(str(QSettings("Wubaiji", "WubaijiUltra").value(_SETTING, "")))


def remember_blender(path: str) -> None:
    QSettings("Wubaiji", "WubaijiUltra").setValue(_SETTING, path)


class BlenderConversion(QObject):
    """Call ``done`` with the GLB path, or with ``None`` when Blender could not produce it."""

    def __init__(
        self, blender: Path, source: Path, done: Callable[[Path | None], None], parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._done: Callable[[Path | None], None] | None = done
        self._target = glb_path_for(source)
        self._before = self._stamp()
        self._process = QProcess(self)
        self._process.setStandardOutputFile(QProcess.nullDevice())
        self._process.setStandardErrorFile(QProcess.nullDevice())
        self._process.finished.connect(self._finished)
        self._process.errorOccurred.connect(self._failed)
        QTimer.singleShot(_TIMEOUT_MS, self, self._process.kill)
        self._process.start(str(blender), conversion_arguments(source, self._target))

    def _stamp(self) -> int:
        try:
            return self._target.stat().st_mtime_ns
        except OSError:
            return 0

    def cancel(self) -> None:
        self._done = None
        self._process.kill()

    def _report(self, result: Path | None) -> None:
        done, self._done = self._done, None
        if done is not None:
            done(result)

    @Slot(int, QProcess.ExitStatus)
    def _finished(self, code: int, status: QProcess.ExitStatus) -> None:
        fresh = self._stamp() not in (0, self._before)
        ok = status == QProcess.ExitStatus.NormalExit and code == 0 and fresh
        self._report(self._target if ok else None)

    @Slot(QProcess.ProcessError)
    def _failed(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._report(None)
