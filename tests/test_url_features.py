"""Test cho src/url_features.py. Chạy: pytest -v"""

import pytest

from src.url_features import (
    FEATURE_NAMES,
    extract_many,
    extract_url_features,
    get_registered_domain,
    normalize_url,
)

# --- Hàm phụ ---------------------------------------------------------------

def test_normalize_adds_scheme_when_missing():
    assert normalize_url("abc.com/login") == "http://abc.com/login"


def test_normalize_keeps_existing_scheme():
    assert normalize_url("https://abc.com") == "https://abc.com"


@pytest.mark.parametrize("host, expected", [
    ("www.momo.vn", "momo.vn"),
    ("login.vietcombank.com.vn", "vietcombank.com.vn"),
    ("vietcombank.com.vn.abc.xyz", "abc.xyz"),  # trò lừa: tên thật nằm ở đầu
    ("192.168.1.10", "192.168.1.10"),
])
def test_registered_domain(host, expected):
    assert get_registered_domain(host) == expected


# --- Link chính thức: không được bị gắn cờ giả mạo -------------------------

@pytest.mark.parametrize("url", [
    "https://www.vietcombank.com.vn",
    "https://portal.vietcombank.com.vn/Personal",
    "https://momo.vn",
    "https://shopee.vn/flash_sale",
])
def test_official_sites_are_not_flagged(url):
    f = extract_url_features(url)
    assert f["brand_in_host"] == 1
    assert f["brand_not_official"] == 0


# --- Link giả mạo ----------------------------------------------------------

def test_fake_bank_link():
    f = extract_url_features("http://vietcombank-xacminh.xyz/dang-nhap?id=1")

    assert f["brand_in_host"] == 1
    assert f["brand_not_official"] == 1
    assert f["has_suspicious_tld"] == 1
    assert f["has_https"] == 0
    assert f["num_hyphens_in_host"] == 1
    assert f["num_suspicious_words"] == 2   # "xacminh" và "dang-nhap"
    assert f["num_query_params"] == 1


def test_brand_hidden_in_subdomain():
    # Nhìn qua tưởng web Vietcombank, nhưng tên miền gốc là abc.xyz
    f = extract_url_features("https://vietcombank.com.vn.abc.xyz/login")
    assert f["brand_not_official"] == 1
    assert f["num_subdomains"] == 3          # vietcombank, com, vn


def test_fake_customer_care_domain_on_vn():
    # Mẫu lừa đảo thật trong PhishVN: đăng ký hẳn tên miền .com.vn, gắn tên ngân hàng ở đầu
    f = extract_url_features("vpbank.hotrokhachhang-khuyenmaithethang11.com.vn")
    assert f["brand_not_official"] == 1
    assert f["is_vn_domain"] == 1
    assert f["num_suspicious_words"] >= 3          # hotro, khachhang, khuyenmai
    assert f["longest_host_part"] == len("hotrokhachhang-khuyenmaithethang11")


def test_short_brand_inside_word_is_not_matched():
    # "vcb" nằm giữa từ khác thì không tính là thương hiệu
    f = extract_url_features("https://abcvcbxyz.com")
    assert f["brand_in_host"] == 0


# --- Các đặc trưng khác ----------------------------------------------------

def test_ip_host():
    f = extract_url_features("http://192.168.1.10/login")
    assert f["has_ip_host"] == 1
    assert f["num_subdomains"] == 0


def test_shortener():
    assert extract_url_features("https://bit.ly/3abcXYZ")["is_shortener"] == 1


def test_at_symbol():
    # Trình duyệt bỏ qua phần trước "@", nên web thật là evil.top
    f = extract_url_features("http://vietcombank.com.vn@evil.top")
    assert f["has_at_symbol"] == 1
    assert f["has_suspicious_tld"] == 1


def test_punycode_host():
    assert extract_url_features("http://xn--vcb-abc.com")["has_punycode"] == 1


def test_vn_domain():
    assert extract_url_features("https://abc.com.vn")["is_vn_domain"] == 1
    assert extract_url_features("https://abc.com")["is_vn_domain"] == 0


def test_url_without_scheme_still_works():
    f = extract_url_features("vcb-hotro.com/otp")
    assert f["host_length"] == len("vcb-hotro.com")
    assert f["path_depth"] == 1
    assert f["brand_not_official"] == 1


def test_uppercase_host_is_lowercased():
    f = extract_url_features("HTTPS://WWW.MOMO.VN")
    assert f["brand_not_official"] == 0
    assert f["has_https"] == 1


def test_weird_url_does_not_crash():
    # "]" làm urlparse báo lỗi "Invalid IPv6 URL"; hàm phải xử lý được
    f = extract_url_features("http://mbfakeapp.com]")
    assert f["host_length"] == len("mbfakeapp.com")


# --- Hình dạng đầu ra ------------------------------------------------------

def test_all_features_are_integers():
    f = extract_url_features("https://example.com/a/b?x=1&y=2")
    assert list(f) == FEATURE_NAMES
    assert all(isinstance(v, int) for v in f.values())


def test_extract_many_returns_one_row_per_url():
    table = extract_many(["https://momo.vn", "http://vcb-otp.xyz"])
    assert table.shape == (2, len(FEATURE_NAMES))
    assert list(table.columns) == FEATURE_NAMES
