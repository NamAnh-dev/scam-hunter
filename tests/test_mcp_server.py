"""Test MCP server: gọi công cụ giống hệt cách một AI sẽ gọi, nhưng dùng model giả."""

import asyncio
import json

import pytest

import app.mcp_server as mcp_server
from tests.test_app import make_checker


@pytest.fixture(autouse=True)
def fake_checker(monkeypatch):
    monkeypatch.setattr(mcp_server, "_checker", make_checker())


def call(tool_name: str, **arguments) -> dict:
    """Gọi một công cụ qua server MCP, trả về kết quả dạng dict."""
    result = asyncio.run(mcp_server.server.call_tool(tool_name, arguments))
    assert not result.is_error, result
    return json.loads(result.content[0].text)


def test_server_lists_four_read_only_tools():
    tools = asyncio.run(mcp_server.server.list_tools())
    assert {t.name for t in tools} == {
        "check_message", "investigate_link", "check_text_signals", "redact_personal_info"}
    assert all(t.annotations.read_only_hint for t in tools)


def test_check_message_tool():
    result = call("check_message", text="Tài khoản bị khóa, vào vcb-xacminh.xyz ngay, gọi 0912345678")
    assert result["verdict"] == "lua_dao"
    assert "0912345678" not in json.dumps(result, ensure_ascii=False)   # đã che SĐT


def test_investigate_link_tool():
    result = call("investigate_link", url="vietcornbank.com.vn")
    assert "lookalike_domain" in {e["tool"] for e in result["evidence"]}


def test_investigate_link_redacts_phone_in_path():
    result = call("investigate_link", url="zalo.me/0912345678")
    assert result["url"] == "zalo.me/[PHONE]"


def test_text_signals_and_redaction_tools():
    signals = call("check_text_signals", text="Gửi em mã OTP với, gấp lắm")
    assert {e["tool"] for e in signals["evidence"]} == {"sensitive_request", "urgency"}

    redacted = call("redact_personal_info", text="Email an@gmail.com, SĐT 0912345678")
    assert redacted["clean_text"] == "Email [EMAIL], SĐT [PHONE]"
