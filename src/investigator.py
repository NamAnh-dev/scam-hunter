"""Các "công cụ điều tra": mỗi công cụ kiểm tra MỘT dấu hiệu và trả về bằng chứng.

Mỗi bằng chứng có điểm:
    +3  dấu hiệu lừa đảo mạnh   (ví dụ: tên ngân hàng gắn vào web không chính thức)
    +1  dấu hiệu yếu            (ví dụ: lời lẽ hối thúc "ngay", "khẩn")
    -2  dấu hiệu an toàn mạnh   (ví dụ: câu dặn "không cung cấp mã cho ai")
    -1  dấu hiệu an toàn yếu    (ví dụ: link tới web chính thức)

Vì sao không chỉ dùng model? Đã đo trong reports/: model link đoán chủ yếu theo đuôi .vn,
model tin nhắn học từ dữ liệu do AI viết. Các công cụ dưới đây dễ giải thích, dễ kiểm tra,
và mỗi công cụ có test riêng. Model chỉ là một nguồn bằng chứng, với trọng số vừa phải.

Thiết kế "công cụ" như hàm nhỏ, đầu vào / đầu ra rõ ràng, để sau này một LLM agent
(qua MCP) có thể gọi đúng các hàm này.
"""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from src.url_features import (
    OFFICIAL_DOMAINS,
    extract_url_features,
    get_registered_domain,
    safe_urlparse,
)

# Web chính thức của thương hiệu trong danh sách, cộng một số web lớn quen thuộc
WELL_KNOWN_DOMAINS = {
    "google.com", "youtube.com", "facebook.com", "zalo.me", "zalo.vn", "tiktok.com",
    "gov.vn", "chinhphu.vn", "vnexpress.net", "tiki.vn", "github.com",
}
OFFICIAL_SET = {domain for domains in OFFICIAL_DOMAINS.values() for domain in domains} | WELL_KNOWN_DOMAINS


@dataclass
class Evidence:
    """Một bằng chứng tìm được."""

    tool: str      # công cụ nào tìm ra
    finding: str   # mô tả bằng tiếng Việt, để hiển thị cho người dùng
    points: int    # dương = đáng ngờ, âm = an toàn


def prepare_text(text: str) -> str:
    """Chuẩn hoá Unicode (NFC) và viết thường, trước khi so khớp từ khoá.

    Vì sao cần NFC? Cùng một chữ "khóa" có thể được lưu theo 2 cách: một ký tự "ó",
    hoặc "o" + dấu sắc rời (NFD, hay gặp khi copy từ một số nguồn). Nhìn giống hệt nhau
    nhưng so sánh chuỗi thì khác, nên phải đưa về một dạng chung trước.
    """
    return unicodedata.normalize("NFC", text).lower()


def remove_accents(text: str) -> str:
    """Bỏ dấu tiếng Việt: "khóa" -> "khoa", "đọc" -> "doc"."""
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def has_no_accents(text: str) -> bool:
    """Cả tin không có dấu nào? SMS thật hay viết kiểu này: "Vui long cung cap ma OTP"."""
    return remove_accents(text) == unicodedata.normalize("NFC", text)


# ---------------------------------------------------------------------------
# Công cụ cho đường link
# ---------------------------------------------------------------------------

def link_domain(url: str) -> str:
    """Tên miền gốc của link. Ví dụ "https://a.b.vietcombank.com.vn/x" -> "vietcombank.com.vn"."""
    host = (safe_urlparse(url).hostname or "").lower()
    return get_registered_domain(host)


def check_official_domain(url: str) -> Evidence | None:
    """Link có trỏ tới web chính thức / web lớn quen thuộc không?"""
    domain = link_domain(url)
    if domain in OFFICIAL_SET or domain.endswith(".gov.vn"):
        # Chỉ -1: web thật vẫn có thể chứa nội dung lừa đảo (ví dụ link nhóm Zalo)
        return Evidence("official_domain", f"Link {domain} là web chính thức hoặc web lớn quen thuộc", -1)
    return None


def check_brand_impersonation(url: str) -> Evidence | None:
    """Có tên ngân hàng / thương hiệu trong link nhưng web gốc lại không phải web của họ?"""
    if extract_url_features(url)["brand_not_official"]:
        return Evidence("brand_impersonation",
                        f"Link có tên thương hiệu nhưng tên miền gốc là {link_domain(url)}, "
                        "không phải web chính thức", 3)
    return None


def check_lookalike_domain(url: str) -> Evidence | None:
    """Tên miền có NHÁI một web chính thức không? Ví dụ vietcornbank.com.vn (rn giống m)."""
    domain = link_domain(url)
    if domain in OFFICIAL_SET:
        return None
    name = domain.split(".")[0]
    best_official, best_similarity = None, 0.0
    for official in sorted(OFFICIAL_SET):   # sorted: thứ tự cố định, lần nào chạy cũng như nhau
        official_name = official.split(".")[0]
        if name == official_name or len(official_name) < 5:   # tên quá ngắn dễ trùng ngẫu nhiên
            continue
        similarity = SequenceMatcher(None, name, official_name).ratio()
        if similarity > best_similarity:
            best_official, best_similarity = official, similarity

    if best_similarity >= 0.85:
        return Evidence("lookalike_domain",
                        f"Tên miền {domain} rất giống web thật {best_official} "
                        f"(giống {best_similarity:.0%})", 3)
    return None


def check_risky_link(url: str) -> Evidence | None:
    """Các dấu hiệu kỹ thuật đáng ngờ của link."""
    f = extract_url_features(url)
    reasons = []
    if f["has_suspicious_tld"]:
        reasons.append("đuôi tên miền hay bị lạm dụng")
    if f["is_shortener"]:
        reasons.append("link rút gọn che mất địa chỉ thật")
    if f["has_ip_host"]:
        reasons.append("dùng địa chỉ IP thay cho tên miền")
    if f["has_at_symbol"]:
        reasons.append("có ký tự @ để đánh lừa")
    if f["has_punycode"]:
        reasons.append("tên miền dùng ký tự lạ (punycode)")
    if reasons:
        return Evidence("risky_link", "Link: " + ", ".join(reasons), min(len(reasons), 2))
    return None


def check_url_model(probability: float) -> Evidence | None:
    """Ý kiến của model link. Trọng số thấp vì đã đo thấy model này hay đoán theo đuôi tên miền."""
    if probability >= 0.9:
        return Evidence("url_model", f"Model link chấm {probability:.0%} khả năng lừa đảo", 1)
    return None


# ---------------------------------------------------------------------------
# Công cụ cho nội dung tin nhắn
# ---------------------------------------------------------------------------

# Các loại thông tin bí mật mà ngân hàng / người quen thật không bao giờ đòi qua tin nhắn
SECRET_WORDS = (r"(mã otp|otp|mật khẩu|mã xác (?:nhận|thực|minh)|từ khôi phục"
                r"|cụm từ bí mật|mã pin|cccd|mã 6 số)")
REQUEST_PATTERN = re.compile(
    # "(?<!thông )báo": "thông báo mã OTP của quý khách là..." là tin THẬT của ngân hàng, không phải đòi mã
    r"(gửi|cung cấp|nhập|đọc|(?<!thông )báo|cho (?:em|anh|chị|mình) xin|chụp)[^.!?\n]{0,40}" + SECRET_WORDS)
WARNING_PATTERN = re.compile(
    r"\b(không|đừng|tuyệt đối không|ko|k)\s+(?:được\s+)?(cung cấp|chia sẻ|gửi|tiết lộ)[^.!?\n]{0,40}"
    r"(mã|otp|mật khẩu|ai)")
# Từ phủ định đứng ngay trước một yêu cầu, ví dụ "KHÔNG cung cấp mã OTP"
NEGATION_BEFORE = re.compile(r"\b(không|đừng|chớ|ko|k)\s+(?:được\s+)?$")

MONEY_BAIT_WORDS = [
    "việc nhẹ lương cao", "hoa hồng", "làm nhiệm vụ", "nhiệm vụ", "trúng thưởng", "nhận quà",
    "lợi nhuận", "đầu tư", "kiếm tiền online", "thu nhập", "hoàn tiền", "nạp tiền", "nhận thưởng",
]
URGENCY_WORDS = [
    "ngay lập tức", "ngay", "khẩn", "gấp", "bị khóa", "bị khoá", "tạm khóa", "tạm khoá",
    "trong 24", "hết hạn", "trước khi", "kẻo",
]

# Bản không dấu của các luật trên, chỉ dùng khi CẢ TIN không có dấu. Bỏ dấu thì nhiều chữ khác nhau thành
# giống nhau, nên phải loại các chữ dễ nhầm: "ngay" (ngày / ngay), "gap" (gặp / gấp), "keo" (kéo / kẻo),
# và "bao ve", "bao mat", "bao dam" (bảo vệ / bảo mật / bảo đảm, không phải "báo").
REQUEST_PLAIN = re.compile(
    remove_accents(REQUEST_PATTERN.pattern).replace("(?<!thong )bao", "(?<!thong )bao(?! (?:ve|mat|dam))"))
WARNING_PLAIN = re.compile(remove_accents(WARNING_PATTERN.pattern))
NEGATION_PLAIN = re.compile(remove_accents(NEGATION_BEFORE.pattern))
AMBIGUOUS_WITHOUT_ACCENTS = {"ngay", "gap", "keo"}


def find_words(words: list[str], text: str) -> list[str]:
    """Các từ khoá có trong tin. Tin không dấu thì so với từ khoá đã bỏ dấu (trừ các chữ dễ nhầm)."""
    if has_no_accents(text):
        plain_words = dict.fromkeys(remove_accents(word) for word in words)   # bỏ trùng, giữ thứ tự
        words = [word for word in plain_words if word not in AMBIGUOUS_WITHOUT_ACCENTS]
    return [word for word in words if word in text]


def check_sensitive_request(text: str) -> Evidence | None:
    """Tin nhắn có đòi mã OTP / mật khẩu / từ khôi phục ví không? Hay chỉ là câu dặn đừng cung cấp?"""
    lower = prepare_text(text)
    if has_no_accents(lower):
        request, warning, negation = REQUEST_PLAIN, WARNING_PLAIN, NEGATION_PLAIN
    else:
        request, warning, negation = REQUEST_PATTERN, WARNING_PATTERN, NEGATION_BEFORE

    # Xét yêu cầu trước: kẻ lừa hay viết "đọc mã OTP cho nhân viên, không chia sẻ cho ai khác".
    # Nếu xét câu dặn trước thì tin này bị coi là an toàn. Bỏ qua yêu cầu nằm ngay sau từ phủ định.
    for match in request.finditer(lower):
        words_before = lower[max(0, match.start() - 20):match.start()]
        if not negation.search(words_before):
            return Evidence("sensitive_request", f'Đòi thông tin bí mật: "{match.group(0)}"', 3)

    if warning.search(lower):
        return Evidence("sensitive_request",
                        "Có câu dặn KHÔNG cung cấp mã / mật khẩu (thường gặp trong tin nhắn thật)", -2)
    return None


def check_money_bait(text: str) -> Evidence | None:
    """Có mồi tiền bạc kiểu "việc nhẹ lương cao", "hoa hồng", "trúng thưởng" không?"""
    lower = prepare_text(text)
    found = find_words(MONEY_BAIT_WORDS, lower)
    if found:
        return Evidence("money_bait", "Mồi tiền bạc: " + ", ".join(found[:3]), 2)
    return None


def check_urgency(text: str) -> Evidence | None:
    """Có hối thúc, doạ dẫm để người đọc không kịp suy nghĩ không?"""
    lower = prepare_text(text)
    found = find_words(URGENCY_WORDS, lower)
    if found:
        return Evidence("urgency", "Lời lẽ hối thúc: " + ", ".join(found[:3]), 1)
    return None


def check_text_model(probability: float) -> Evidence | None:
    """Ý kiến của model tin nhắn (học từ dữ liệu do AI viết, nên chỉ là bằng chứng vừa phải)."""
    if probability >= 0.9:
        return Evidence("text_model", f"Model tin nhắn chấm {probability:.0%} khả năng lừa đảo", 2)
    if probability >= 0.7:
        return Evidence("text_model", f"Model tin nhắn chấm {probability:.0%} khả năng lừa đảo", 1)
    if probability <= 0.2:
        return Evidence("text_model", f"Model tin nhắn chấm chỉ {probability:.0%} khả năng lừa đảo", -1)
    return None


LINK_TOOLS = [check_official_domain, check_brand_impersonation, check_lookalike_domain, check_risky_link]
TEXT_TOOLS = [check_sensitive_request, check_money_bait, check_urgency]
