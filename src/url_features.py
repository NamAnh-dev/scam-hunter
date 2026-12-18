"""Biến một đường link (URL) thành các con số để model học.

Model không đọc được chữ, nên ta mô tả mỗi link bằng các đặc trưng (feature)
đơn giản, mỗi cái trả lời một câu hỏi mà người cẩn thận hay tự hỏi:

    "Link có quá dài không?"                   -> url_length
    "Tên miền có nhiều dấu gạch ngang không?"  -> num_hyphens_in_host
    "Có tên ngân hàng mà không phải web thật?" -> brand_not_official
    ...

Toàn bộ chỉ dùng thư viện có sẵn của Python (re, urllib, ipaddress),
nên dễ đọc và không cần cài thêm gì.
"""

import ipaddress
import re
from urllib.parse import urlparse

import pandas as pd

# ---------------------------------------------------------------------------
# 1. Các danh sách tra cứu
#    Tự soạn, nên đối chiếu lại với trang chính thức trước khi dùng thật.
# ---------------------------------------------------------------------------

# Từ khoá thương hiệu hay bị giả mạo -> tên miền chính thức của thương hiệu đó
OFFICIAL_DOMAINS = {
    "vietcombank": {"vietcombank.com.vn"},
    "vcb": {"vietcombank.com.vn"},
    "techcombank": {"techcombank.com", "techcombank.com.vn"},
    "mbbank": {"mbbank.com.vn"},
    "bidv": {"bidv.com.vn"},
    "agribank": {"agribank.com.vn"},
    "vietinbank": {"vietinbank.vn"},
    "vpbank": {"vpbank.com.vn"},
    "tpbank": {"tpb.vn"},
    "sacombank": {"sacombank.com.vn"},
    "momo": {"momo.vn"},
    "zalopay": {"zalopay.vn"},
    "shopee": {"shopee.vn"},
    "lazada": {"lazada.vn"},
    # Bổ sung sau khi phân tích lỗi trên PhishVN (các thương hiệu hay bị giả mạo)
    "acb": {"acb.com.vn"},
    "shinhan": {"shinhan.com.vn"},
    "ocb": {"ocb.com.vn"},
    "hdbank": {"hdbank.com.vn"},
    "vib": {"vib.com.vn"},
    "seabank": {"seabank.com.vn"},
    "msb": {"msb.com.vn"},
    "eximbank": {"eximbank.com.vn"},
    "publicbank": {"publicbank.com.vn"},
    "evn": {"evn.com.vn"},
    "viettel": {"viettel.vn", "viettel.com.vn"},
    "vnpost": {"vnpost.vn"},
    "facebook": {"facebook.com"},
    "zalo": {"zalo.me", "zalo.vn"},
}

# Đuôi tên miền rẻ, hay gặp trong các vụ lừa đảo
SUSPICIOUS_TLDS = {"xyz", "top", "online", "site", "click", "icu", "cc", "shop", "info", "link"}

# Dịch vụ rút gọn link: che mất địa chỉ thật phía sau
URL_SHORTENERS = {"bit.ly", "tinyurl.com", "t.ly", "shorturl.at", "rb.gy", "cutt.ly", "is.gd"}

# Từ hay xuất hiện trong link lừa đảo (đã bỏ dấu)
SUSPICIOUS_WORDS = [
    "login", "dang-nhap", "dangnhap", "verify", "xac-minh", "xacminh",
    "update", "cap-nhat", "capnhat", "otp", "bao-mat", "secure",
    "tai-khoan", "account", "nhan-qua", "trung-thuong",
    # Kiểu tên miền "chăm sóc khách hàng" giả, ví dụ vpbank.hotrokhachhang-uudai-thang11.com.vn
    "hotro", "cham-soc", "chamsoc", "khachhang", "cskh", "uudai", "khuyenmai", "tructuyen",
]

# Tên miền cấp 2 của Việt Nam: với "abc.com.vn" thì phần đăng ký là "abc.com.vn"
VN_SECOND_LEVEL = {"com.vn", "net.vn", "org.vn", "edu.vn", "gov.vn"}

# Thứ tự cột cố định, để bảng đặc trưng luôn giống nhau giữa train và predict
FEATURE_NAMES = [
    "url_length",
    "host_length",
    "num_dots_in_host",
    "num_hyphens_in_host",
    "num_digits_in_url",
    "num_subdomains",
    "longest_host_part",
    "path_depth",
    "num_query_params",
    "has_https",
    "has_ip_host",
    "has_at_symbol",
    "has_punycode",
    "is_shortener",
    "is_vn_domain",
    "has_suspicious_tld",
    "num_suspicious_words",
    "brand_in_host",
    "brand_not_official",
]


# ---------------------------------------------------------------------------
# 2. Hàm phụ
# ---------------------------------------------------------------------------

def normalize_url(url: str) -> str:
    """Thêm "http://" nếu link thiếu, để urlparse tách đúng phần tên miền.

    Ví dụ: "vcb-xacminh.com/login" -> "http://vcb-xacminh.com/login"
    """
    url = url.strip()
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = "http://" + url
    return url


def safe_urlparse(url: str):
    """urlparse nhưng không bao giờ báo lỗi.

    Link do người dùng gõ có thể lạ, ví dụ "http://abc.com]" làm urlparse báo lỗi
    "Invalid IPv6 URL". Khi đó bỏ hết ngoặc vuông rồi thử lại.
    """
    try:
        return urlparse(normalize_url(url))
    except ValueError:
        return urlparse(normalize_url(re.sub(r"[\[\]]", "", url)))


def is_ip_address(host: str) -> bool:
    """Tên miền có phải là địa chỉ IP (ví dụ 192.168.1.10) không?"""
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def get_registered_domain(host: str) -> str:
    """Lấy tên miền "gốc" mà người ta đăng ký mua.

    Ví dụ:
        "login.vietcombank.com.vn"  -> "vietcombank.com.vn"
        "vietcombank.com.vn.abc.xyz" -> "abc.xyz"   (đây là trò lừa phổ biến!)
        "www.momo.vn"               -> "momo.vn"
        "192.168.1.10"              -> "192.168.1.10"  (IP thì giữ nguyên)
    """
    if is_ip_address(host):
        return host

    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in VN_SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def find_brands(host: str) -> list[str]:
    """Trả về các thương hiệu xuất hiện trong tên miền.

    So khớp theo từng "mảnh" tách bởi dấu chấm và gạch ngang, để "vcb"
    trong "vcb-hotro.com" được tính, còn "vcb" nằm giữa một từ khác thì không.
    """
    pieces = set(re.split(r"[.-]", host))
    found = []
    for brand in OFFICIAL_DOMAINS:
        if brand in pieces:
            found.append(brand)
    return found


# ---------------------------------------------------------------------------
# 3. Hàm chính
# ---------------------------------------------------------------------------

def extract_url_features(url: str) -> dict[str, int]:
    """Trích 19 đặc trưng từ một link. Mọi giá trị đều là số nguyên.

    Ví dụ:
        >>> f = extract_url_features("http://vietcombank-xacminh.xyz/login")
        >>> f["brand_not_official"], f["has_suspicious_tld"]
        (1, 1)
    """
    url = url.strip()
    parsed = safe_urlparse(url)
    host = (parsed.hostname or "").lower()
    domain = get_registered_domain(host)
    tld = host.rsplit(".", 1)[-1] if "." in host else ""
    url_lower = url.lower()

    brands = find_brands(host)
    # Có tên thương hiệu trong link, nhưng tên miền gốc KHÔNG phải web chính thức
    brand_not_official = any(domain not in OFFICIAL_DOMAINS[b] for b in brands)

    path_parts = [p for p in parsed.path.split("/") if p]
    query_parts = [q for q in parsed.query.split("&") if q]

    features = {
        "url_length": len(url),
        "host_length": len(host),
        "num_dots_in_host": host.count("."),
        "num_hyphens_in_host": host.count("-"),
        "num_digits_in_url": sum(ch.isdigit() for ch in url),
        "num_subdomains": max(host.count(".") - domain.count("."), 0),
        # Mảnh dài nhất giữa các dấu chấm. Web lừa đảo hay có mảnh rất dài như
        # "hotrokhachhang-khuyenmaithethang11"; web cơ quan thì nhiều mảnh ngắn.
        "longest_host_part": max((len(part) for part in host.split(".")), default=0),
        "path_depth": len(path_parts),
        "num_query_params": len(query_parts),
        "has_https": int(url_lower.startswith("https://")),
        "has_ip_host": int(is_ip_address(host)),
        "has_at_symbol": int("@" in url),
        "has_punycode": int("xn--" in host),
        "is_shortener": int(domain in URL_SHORTENERS),
        "is_vn_domain": int(tld == "vn"),
        "has_suspicious_tld": int(tld in SUSPICIOUS_TLDS),
        "num_suspicious_words": sum(word in url_lower for word in SUSPICIOUS_WORDS),
        "brand_in_host": int(len(brands) > 0),
        "brand_not_official": int(brand_not_official),
    }

    # Kiểm tra an toàn: đảm bảo không quên / thừa cột nào so với FEATURE_NAMES
    assert list(features) == FEATURE_NAMES
    return features


def extract_many(urls: list[str]) -> pd.DataFrame:
    """Trích đặc trưng cho nhiều link, trả về bảng: mỗi dòng 1 link, mỗi cột 1 đặc trưng."""
    rows = [extract_url_features(url) for url in urls]
    return pd.DataFrame(rows, columns=FEATURE_NAMES)
