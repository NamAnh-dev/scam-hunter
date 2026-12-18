"""Che thông tin cá nhân (PII) trong tin nhắn trước khi xử lý.

Vì sao cần? Tin nhắn người dùng gửi lên có thể chứa số điện thoại, email,
số tài khoản của chính họ hoặc người thân. Mình chỉ cần NỘI DUNG lừa đảo,
không cần những thông tin đó, nên che đi ngay từ bước đầu tiên.

Ba loại được che:
    - Email                      -> [EMAIL]
    - Số điện thoại Việt Nam     -> [PHONE]
    - Số tài khoản / số thẻ      -> [ACCOUNT]   (dãy 8-19 chữ số)

Tên miền trong đường link thì GIỮ NGUYÊN, vì đó là bằng chứng lừa đảo mà model cần xem,
kể cả khi tên miền có chữ số (vcb-123456789.com). Nhưng phần đường dẫn phía sau
vẫn được che, vì link kiểu "zalo.me/0912345678" chứa thẳng số điện thoại.

Giới hạn đã biết (ghi rõ để không hiểu nhầm):
    - Số tiền viết liền không dấu chấm, ví dụ "50000000", dài từ 8 chữ số
      sẽ bị che nhầm thành [ACCOUNT]. Số tiền viết "50.000.000" thì không bị.
    - Tên người và địa chỉ chưa được che (cần model NER, để sau).
"""

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 1. Các mẫu regex
# ---------------------------------------------------------------------------

# Email: phần tên + @ + tên miền có dấu chấm. Ví dụ: an.nguyen@gmail.com
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# Link: bắt đầu bằng http(s):// hoặc www., hoặc là tên miền trần
# với đuôi phổ biến (vcb-xacminh.com, abc.com.vn/login ...).
#   - Không lấy ngoặc, dấu nháy (người ta hay viết "[abc.com]" hoặc "(abc.com)").
#   - Ký tự cuối không được là dấu câu, để "vào abc.com/x." không dính dấu chấm cuối câu.
URL_PATTERN = re.compile(
    r"(?:https?://|www\.)[^\s\[\]<>\"'()]*[^\s\[\]<>\"'().,;:!?]"
    r"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*"
    r"\.(?:com|vn|net|org|info|xyz|top|online|site|shop|app|me|cc|link|click|icu)\b"
    r"(?:/\S*)?",
    flags=re.IGNORECASE,
)

# Số điện thoại VN: bắt đầu bằng 0, 84 hoặc +84, sau đó 9-10 chữ số.
# Giữa các chữ số có thể có dấu cách, dấu chấm hoặc gạch ngang:
#   0912345678 | 0912 345 678 | 0912.345.678 | +84 912 345 678
# (?<!\d) và (?!\d): không bắt đầu / kết thúc giữa một dãy số dài hơn.
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+84|84|0)(?:[\s.-]?\d){9,10}(?!\d)")

# Số tài khoản / số thẻ: 8-19 chữ số, có thể cách nhau bằng dấu cách
# hoặc gạch ngang (thẻ hay viết 4111 1111 1111 1111).
# KHÔNG cho phép dấu chấm, để số tiền như 50.000.000 không bị che.
ACCOUNT_PATTERN = re.compile(r"(?<!\d)\d(?:[\s-]?\d){7,18}(?!\d)")


# ---------------------------------------------------------------------------
# 2. Kết quả trả về
# ---------------------------------------------------------------------------

@dataclass
class RedactionResult:
    """Tin nhắn sau khi che, kèm số lượng mỗi loại đã che."""

    text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        """Tổng số chỗ đã che."""
        return sum(self.counts.values())


# ---------------------------------------------------------------------------
# 3. Hàm chính
# ---------------------------------------------------------------------------

def redact_pii(text: str) -> RedactionResult:
    """Che email, số điện thoại và số tài khoản trong `text`.

    Thứ tự xử lý quan trọng:
        1. Che email trước (vì email chứa tên miền, dễ bị nhận nhầm là link).
        2. Tách tin nhắn thành các đoạn "link" và "không phải link".
        3. Chỉ che số điện thoại và số tài khoản ở đoạn không phải link.

    Ví dụ:
        >>> redact_pii("Goi 0912345678 hoac vao vcb-xacminh.com").text
        'Goi [PHONE] hoac vao vcb-xacminh.com'
    """
    counts = {"email": 0, "phone": 0, "account": 0}

    # Bước 1: che email
    text, counts["email"] = EMAIL_PATTERN.subn("[EMAIL]", text)

    # Bước 2 + 3: đi qua từng đoạn, chỉ che ở đoạn không phải link
    clean_parts = []
    for is_url, part in split_by_urls(text):
        if is_url:
            # Giữ nguyên tên miền (bằng chứng), nhưng vẫn che số trong phần đường dẫn:
            # link kiểu "zalo.me/0912345678" chứa thẳng số điện thoại.
            host, path = split_host_and_path(part)
            path, n_phone, n_account = redact_numbers(path)
            part = host + path
        else:
            part, n_phone, n_account = redact_numbers(part)
        counts["phone"] += n_phone
        counts["account"] += n_account
        clean_parts.append(part)

    return RedactionResult(text="".join(clean_parts), counts=counts)


def redact_numbers(text: str) -> tuple[str, int, int]:
    """Che số điện thoại rồi số tài khoản. Trả về (văn bản mới, số SĐT đã che, số STK đã che).

    Che số điện thoại trước, vì số điện thoại cũng là một dãy chữ số:
    nếu che tài khoản trước thì số điện thoại sẽ bị gọi sai tên.
    """
    text, n_phone = PHONE_PATTERN.subn("[PHONE]", text)
    text, n_account = ACCOUNT_PATTERN.subn("[ACCOUNT]", text)
    return text, n_phone, n_account


def split_host_and_path(url: str) -> tuple[str, str]:
    """Tách link thành (phần đến hết tên miền, phần còn lại).

    Ví dụ:
        >>> split_host_and_path("https://zalo.me/0912345678")
        ('https://zalo.me', '/0912345678')
    """
    match = re.match(r"((?:https?://)?[^/?#]*)(.*)", url, flags=re.IGNORECASE | re.DOTALL)
    return match.group(1), match.group(2)


def split_by_urls(text: str) -> list[tuple[bool, str]]:
    """Tách `text` thành danh sách (là_link, đoạn_văn_bản).

    Ví dụ:
        >>> split_by_urls("vao abc.com ngay")
        [(False, 'vao '), (True, 'abc.com'), (False, ' ngay')]
    """
    parts = []
    last_end = 0

    for match in URL_PATTERN.finditer(text):
        start, end = match.span()
        if start > last_end:
            parts.append((False, text[last_end:start]))
        parts.append((True, match.group()))
        last_end = end

    if last_end < len(text):
        parts.append((False, text[last_end:]))

    return parts
