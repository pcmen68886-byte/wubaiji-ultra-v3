"""The local MCP connection and the Blender conversion command."""

import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from wubaiji.application.context import create_application_context
from wubaiji.infrastructure.blender_convert import conversion_arguments, glb_path_for
from wubaiji.ui.shell.ai_connect import LocalMcpServer, build_server, client_config

_TOKEN = "test-token-0123456789-0123456789-abc"


@pytest.fixture
def qapp() -> QApplication:
    existing = QApplication.instance()
    return existing if isinstance(existing, QApplication) else QApplication([])


def _post(url: str, body: dict, token: str) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        json.dumps(body).encode(),
        {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {token}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, ""


def test_server_needs_the_token_and_answers_on_the_qt_thread(qapp: QApplication) -> None:
    ctx = create_application_context()
    server = LocalMcpServer()
    server.start(ctx.mcp_runtime.services, read_only=True, token=_TOKEN, port=0)
    hello = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
    }
    results: list[tuple[int, str]] = []
    client = threading.Thread(
        target=lambda: results.extend((_post(server.url, hello, "wrong"), _post(server.url, hello, _TOKEN)))
    )
    client.start()
    deadline = time.monotonic() + 20
    while client.is_alive() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
    server.stop()
    ctx.close()
    assert results[0][0] == 401
    assert results[1][0] == 200
    assert "raylight" in results[1][1]
    assert not server.running


def test_read_only_server_has_no_write_tools(qapp: QApplication) -> None:
    import asyncio

    ctx = create_application_context()
    names = lambda read_only: {  # noqa: E731
        tool.name for tool in asyncio.run(build_server(ctx.mcp_runtime.services, read_only=read_only).list_tools())
    }
    safe, full = names(True), names(False)
    ctx.close()
    assert safe < full
    assert not safe & {"save_project", "set_channels", "transport", "patch_fixtures"}


def test_client_config_carries_url_and_token() -> None:
    config = json.loads(client_config("http", "http://127.0.0.1:8765/mcp", _TOKEN))
    assert config["mcpServers"]["raylight"]["headers"]["Authorization"] == f"Bearer {_TOKEN}"


def test_blender_never_runs_embedded_scripts(tmp_path: Path) -> None:
    source = tmp_path / "stage.blend"
    arguments = conversion_arguments(source, glb_path_for(source))
    assert arguments.index("--disable-autoexec") < arguments.index(str(source.resolve()))
    assert arguments[-1].endswith("stage.raylight.glb")
