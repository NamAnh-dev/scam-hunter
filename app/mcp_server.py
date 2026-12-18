"""MCP server: cho một AI (Claude Desktop, Claude Code...) gọi các công cụ điều tra của Scam Hunter.

MCP (Model Context Protocol) là một chuẩn chung để AI gọi "công cụ" bên ngoài.
Thay vì AI tự đoán, nó có thể gọi đúng các hàm đã có test của mình, ví dụ:
    "Tin nhắn này có lừa đảo không?"  -> AI gọi check_message(...)
    "Link này có phải web thật không?" -> AI gọi investigate_link(...)

Chạy thử (từ thư mục scam-hunter):
    python -m app.mcp_server
Cách kết nối với Claude Code / Claude Desktop: xem README, mục "Dùng với AI qua MCP".

An toàn:
    - Mọi công cụ đều che thông tin cá nhân trước khi trả kết quả cho AI.
    - Không công cụ nào mở trang web hay gửi gì ra mạng: chỉ phân tích chuỗi ký tự của link.
"""

import sys
from pathlib import Path

# Cho phép "import src..." dù AI khởi động server từ thư mục nào
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from src.checker import ScamChecker  # noqa: E402
from src.investigator import LINK_TOOLS, TEXT_TOOLS, check_url_model  # noqa: E402
from src.pii import redact_pii  # noqa: E402

server = MCPServer(
    "scam-hunter",
    instructions=(
        "Công cụ kiểm tra tin nhắn và đường link lừa đảo cho người Việt. "
        "Kết quả chỉ là cảnh báo, không phải kết luận chắc chắn. Không bao giờ khuyên người dùng "
        "mở link đáng ngờ, nhập OTP hay chuyển tiền."
    ),
)

# Mọi công cụ chỉ đọc, không thay đổi gì, không truy cập mạng
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

_checker: ScamChecker | None = None


def get_checker() -> ScamChecker:
    """Nạp model lần đầu cần dùng, các lần sau dùng lại (test có thể gán sẵn _checker)."""
    global _checker
    if _checker is None:
        _checker = ScamChecker()
    return _checker


@server.tool(annotations=READ_ONLY)
def check_message(text: str) -> dict:
    """Kiểm tra toàn diện một tin nhắn (2 model + 8 công cụ điều tra).

    Trả về: verdict (lua_dao / chua_chac / an_toan), tổng điểm, danh sách bằng chứng có điểm,
    và nhật ký từng bước. Tin nhắn trả về đã được che số điện thoại, email, số tài khoản.
    """
    result = get_checker().check(text).to_dict()
    result.pop("text_probability", None)   # AI đọc bằng chứng là đủ, bớt số liệu gây rối
    return result


@server.tool(annotations=READ_ONLY)
def investigate_link(url: str) -> dict:
    """Điều tra MỘT đường link: web chính thức? giả danh thương hiệu? tên miền nhái? dấu hiệu kỹ thuật?

    Chỉ phân tích chuỗi ký tự của link, KHÔNG mở trang web.
    """
    url = redact_pii(url).text   # link có thể chứa số điện thoại, ví dụ zalo.me/09...
    probability = get_checker().url_probability(url)
    evidence = [check_url_model(probability)] + [tool(url) for tool in LINK_TOOLS]
    found = [vars(e) for e in evidence if e is not None]
    return {
        "url": url,
        "url_model_probability": round(probability, 3),
        "evidence": found,
        "total_points": sum(e["points"] for e in found),
    }


@server.tool(annotations=READ_ONLY)
def check_text_signals(text: str) -> dict:
    """Chỉ chạy 3 công cụ đọc nội dung: đòi mã OTP / mật khẩu? mồi tiền bạc? lời lẽ hối thúc?"""
    clean_text = redact_pii(text).text
    found = [vars(e) for e in (tool(clean_text) for tool in TEXT_TOOLS) if e is not None]
    return {"clean_text": clean_text, "evidence": found}


@server.tool(annotations=READ_ONLY)
def redact_personal_info(text: str) -> dict:
    """Che số điện thoại, email, số tài khoản trong một đoạn văn bản."""
    result = redact_pii(text)
    return {"clean_text": result.text, "counts": result.counts}


if __name__ == "__main__":
    server.run()   # mặc định giao tiếp qua stdin/stdout (stdio), cách Claude Desktop/Code dùng
