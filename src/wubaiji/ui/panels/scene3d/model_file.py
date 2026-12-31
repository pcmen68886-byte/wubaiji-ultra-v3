"""Shared non-blocking model picker and inline feedback for the stage panels."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QFileDialog, QLabel, QWidget

from wubaiji.ui.theme.stylesheet import set_widget_semantic_props

from .blender_import import BlenderConversion, remember_blender, remembered_blender
from .viewmodel import Scene3DViewModel


class ModelFilePrompt(QLabel):
    def __init__(self, vm: Scene3DViewModel, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = vm
        self._dialog: QFileDialog | None = None
        self._replace_id: str | None = None
        self._conversion: BlenderConversion | None = None
        self.setObjectName("sceneModelStatus")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.hide()

    def choose(self, *, replace_id: str | None = None) -> None:
        if self._dialog is not None or self._conversion is not None:
            return
        self.hide()
        self._replace_id = replace_id
        title = "重新链接三维模型" if replace_id is not None else "导入三维模型"
        dialog = QFileDialog(self.parentWidget(), title)
        dialog.setObjectName("sceneModelPicker")
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilter("三维模型 (*.glb *.gltf *.fbx *.obj *.blend)")
        dialog.finished.connect(self._finished)
        self._dialog = dialog
        dialog.open()

    def reset(self) -> None:
        """Dismiss a pending choice when its owning view or project changes."""
        if self._dialog is not None:
            self._dialog.reject()
        if self._conversion is not None:
            self._conversion.cancel()
            self._conversion = None
        self.hide()

    @Slot(int)
    def _finished(self, result: int) -> None:
        dialog = self._dialog
        if dialog is None or self.sender() is not dialog:
            return
        self._dialog = None
        dialog.deleteLater()
        if result != QFileDialog.DialogCode.Accepted.value:
            return
        files = dialog.selectedFiles()
        if not files or not files[0]:
            return
        if Path(files[0]).suffix.lower() == ".blend":
            self._convert(Path(files[0]))
        else:
            self._import(files[0])

    def _status(self, text: str, variant: str) -> None:
        self.setText(text)
        set_widget_semantic_props(self, role="status_indicator", variant=variant)
        self.show()

    def _convert(self, source: Path) -> None:
        blender = remembered_blender()
        if blender is None:
            chosen, _ = QFileDialog.getOpenFileName(
                self.parentWidget(), "找到本机的 blender.exe", "", "Blender (blender*)"
            )
            if not chosen:
                self._status(
                    "导入 .blend 需要本机安装 Blender（blender.org）。也可以在 Blender 里导出 .glb 后导入。", "danger"
                )
                return
            remember_blender(chosen)
            blender = Path(chosen)
        self._status(f"正在用 Blender 转换 · {source.name} …", "success")

        def done(target: Path | None) -> None:
            self._conversion = None
            if target is None:
                self._status("Blender 转换失败 · 请确认文件能在 Blender 中打开，且所在文件夹可写。", "danger")
            else:
                self._import(str(target))

        self._conversion = BlenderConversion(blender, source, done, self)

    def _import(self, file: str) -> None:
        try:
            self._vm.import_model_file(file, replace_id=self._replace_id)
        except (OSError, RuntimeError, ValueError) as exc:
            message = {
                "uneditable-model": "模型已锁定，请先解锁。",
                "no-project": "请先打开工程。",
                "unsupported-model": "请选择 GLB、glTF、FBX 或 OBJ 文件。",
                "missing-or-duplicate-id": "模型已移除或标识重复，请检查三维对象。",
            }.get(str(exc), "请检查模型文件是否存在，并选择可读取的本地文件。")
            self.setText(f"导入失败 · {message}")
            set_widget_semantic_props(self, role="status_indicator", variant="danger")
        else:
            action = "已重新链接" if self._replace_id is not None else "已添加模型引用"
            self.setText(f"{action} · {Path(file).name}  ·  Ctrl+Z 可撤销")
            set_widget_semantic_props(self, role="status_indicator", variant="success")
        self.show()
