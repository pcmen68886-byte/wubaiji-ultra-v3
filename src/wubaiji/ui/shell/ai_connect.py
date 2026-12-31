"""Let an AI assistant on this computer drive the open project over MCP.

The server listens on 127.0.0.1 only, needs a secret token, and is off until the user starts it.
Its event loop is pumped from the Qt thread, so every tool runs where the interface state lives.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import logging
import secrets
import socket
from typing import Any, Final

from PySide6.QtCore import QObject, QSettings, QTimer, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

_LOG = logging.getLogger(__name__)
PORT: Final = 8765
_PUMP_MS: Final = 15


def access_token() -> str:
    """One token per user, so a configured assistant keeps working after a restart."""
    settings = QSettings("Wubaiji", "WubaijiUltra")
    token = str(settings.value("mcp/token", ""))
    if len(token) < 32:
        token = secrets.token_urlsafe(32)
        settings.setValue("mcp/token", token)
    return token


def require_token(app: Any, token: str) -> Any:
    expected = f"Bearer {token}".encode()

    async def guarded(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http" and not hmac.compare_digest(
            dict(scope["headers"]).get(b"authorization", b""), expected
        ):
            await send({"type": "http.response.start", "status": 401, "headers": []})
            await send({"type": "http.response.body", "body": b"unauthorized"})
            return
        await app(scope, receive, send)

    return guarded


def build_server(services: Any, *, read_only: bool) -> Any:
    """The full tool set, or only the query tools."""
    from mcp.server.mcpserver import MCPServer
    from mcp.types import ToolAnnotations

    from wubaiji.infrastructure.ai._mcp_dispatcher import _McpDispatcher
    from wubaiji.infrastructure.ai._mcp_tools_read import register_read_tools
    from wubaiji.infrastructure.ai.mcp_server import create_mcp_server

    if not read_only:
        server, _ = create_mcp_server(services, name="raylight")
        return server
    server = MCPServer(name="raylight", version="3.0.0")
    register_read_tools(
        server, _McpDispatcher(services), services, ToolAnnotations(read_only_hint=True, destructive_hint=False)
    )
    return server


class LocalMcpServer(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._server: Any = None
        self._task: asyncio.Task[None] | None = None
        self._socket: socket.socket | None = None
        self._pumping = False
        self._timer = QTimer(self)
        self._timer.setInterval(_PUMP_MS)
        self._timer.timeout.connect(self._pump)
        self.read_only = True
        self.port = PORT

    @property
    def running(self) -> bool:
        return self._server is not None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/mcp"

    def start(self, services: Any, *, read_only: bool, token: str, port: int = PORT) -> None:
        import uvicorn

        class _Server(uvicorn.Server):
            def capture_signals(self) -> Any:  # the desktop application owns process signals
                return contextlib.nullcontext()

        self.stop()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind(("127.0.0.1", port))  # raises OSError when the port is taken
            listener.listen()  # clients may connect before the first pump
            app = build_server(services, read_only=read_only).streamable_http_app()
        except BaseException:
            listener.close()
            raise
        config = uvicorn.Config(
            require_token(app, token),
            log_config=None,  # a windowed build has no stdout for uvicorn's default handlers
            access_log=False,
            loop="asyncio",
            http="h11",
            ws="none",
            lifespan="on",
            timeout_graceful_shutdown=1,
        )
        self._socket = listener
        self.port = listener.getsockname()[1]
        self.read_only = read_only
        self._server = _Server(config)
        self._loop = asyncio.new_event_loop()
        self._task = self._loop.create_task(self._server.serve(sockets=[listener]))
        self._timer.start()

    @Slot()
    def _pump(self) -> None:
        loop = self._loop
        if loop is None or self._pumping:  # a tool may open a nested Qt loop
            return
        self._pumping = True
        try:
            loop.call_soon(loop.stop)
            loop.run_forever()
        finally:
            self._pumping = False

    @Slot()
    def stop(self) -> None:
        self._timer.stop()
        loop, task, server = self._loop, self._task, self._server
        self._loop = self._task = self._server = None
        if loop is not None and task is not None and server is not None:
            server.should_exit = True
            server.force_exit = True
            try:
                loop.run_until_complete(asyncio.wait_for(task, 3))
            except (TimeoutError, OSError, RuntimeError):  # shutting down must never take the application with it
                _LOG.warning("The local MCP server did not stop cleanly", exc_info=True)
            finally:
                loop.close()
        if self._socket is not None:
            self._socket.close()
            self._socket = None


def client_config(kind: str, url: str, token: str) -> str:
    header = f"Bearer {token}"
    if kind == "claude-code":
        return f'claude mcp add --transport http raylight {url} --header "Authorization: {header}"'
    if kind == "claude-desktop":  # needs Node.js: Claude Desktop starts a local bridge process
        server: dict[str, Any] = {
            "command": "npx",
            "args": ["-y", "mcp-remote", url, "--header", "Authorization:${AUTH}"],
            "env": {"AUTH": header},
        }
    else:
        server = {"url": url, "headers": {"Authorization": header}}
    return json.dumps({"mcpServers": {"raylight": server}}, indent=2)


class AiConnectDialog(QDialog):
    def __init__(self, services: Any, server: LocalMcpServer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._services = services
        self._server = server
        self.setObjectName("ai_connect_dialog")
        self.setWindowTitle("连接 AI 助手 (MCP)")
        self.resize(640, 400)
        layout = QVBoxLayout(self)
        intro = QLabel("开启后，本机上的 AI 助手可以查看当前工程。三步：开启 → 复制配置 → 粘贴到助手里。")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._write = QCheckBox("允许 AI 修改工程和控制播放（如已接真实设备，灯光和水泵会跟着动作）")
        self._write.setChecked(server.running and not server.read_only)
        layout.addWidget(self._write)
        row = QHBoxLayout()
        self._toggle = QPushButton()
        self._toggle.setObjectName("ai_connect_toggle")
        self._toggle.clicked.connect(self._switch)
        row.addWidget(self._toggle)
        self._state = QLabel()
        self._state.setWordWrap(True)
        row.addWidget(self._state, 1)
        layout.addLayout(row)
        self._client = QComboBox()
        self._client.addItem("Claude Code（在终端里运行这条命令）", "claude-code")
        self._client.addItem("Claude 桌面版（写入配置文件，需要 Node.js）", "claude-desktop")
        self._client.addItem("Cursor 等支持 HTTP 的客户端", "http")
        self._client.currentIndexChanged.connect(self._refresh)
        layout.addWidget(self._client)
        self._config = QPlainTextEdit()
        self._config.setReadOnly(True)
        layout.addWidget(self._config, 1)
        self._copy = QPushButton("复制配置")
        self._copy.clicked.connect(self._copy_config)
        layout.addWidget(self._copy)
        self._write.toggled.connect(self._permission_changed)
        self._refresh()

    def _start(self) -> None:
        try:
            self._server.start(self._services, read_only=not self._write.isChecked(), token=access_token())
        except OSError:
            self._refresh()
            self._state.setText(f"无法开启：端口 {PORT} 被占用。关闭占用它的程序后再试。")
            return
        self._refresh()

    @Slot()
    def _switch(self) -> None:
        if self._server.running:
            self._server.stop()
            self._refresh()
        else:
            self._start()

    @Slot()
    def _permission_changed(self) -> None:
        if self._server.running:  # apply the new permission at once
            self._start()

    @Slot()
    def _refresh(self) -> None:
        running = self._server.running
        self._toggle.setText("关闭连接" if running else "开启连接")
        mode = "只读" if self._server.read_only else "可修改"
        self._state.setText(f"已开启（{mode}）· 仅本机可访问 · 关闭软件即停止" if running else "未开启")
        self._config.setPlainText(client_config(str(self._client.currentData()), self._server.url, access_token()))
        self._copy.setEnabled(running)

    @Slot()
    def _copy_config(self) -> None:
        QApplication.clipboard().setText(self._config.toPlainText())
        self._state.setText("已复制。配置里含有密钥，请不要发给别人。")


def show_ai_connect_dialog(ctx: Any, parent: QWidget) -> QDialog | None:
    runtime = getattr(ctx, "mcp_runtime", None)
    services = getattr(runtime, "services", None)
    if services is None:
        return None
    server = next((c for c in parent.children() if isinstance(c, LocalMcpServer)), None)
    if server is None:
        server = LocalMcpServer(parent)
        if app := QApplication.instance():
            app.aboutToQuit.connect(server.stop)
    dialog = AiConnectDialog(services, server, parent)
    dialog.open()
    return dialog
