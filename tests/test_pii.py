"""Test cho src/pii.py. Chạy: pytest -v"""

import pytest

from src.pii import redact_pii, split_by_urls

# --- Số điện thoại ---------------------------------------------------------

@pytest.mark.parametrize("phone", [
    "0912345678",        # viết liền
    "0912 345 678",      # cách bằng dấu cách
    "0912.345.678",      # cách bằng dấu chấm
    "+84 912 345 678",   # đầu số quốc tế
    "84912345678",       # đầu 84 không có dấu +
    "02838123456",       # số bàn 11 chữ số
])
def test_phone_is_redacted(phone):
    result = redact_pii(f"Lien he {phone} de nhan qua")
    assert result.text == "Lien he [PHONE] de nhan qua"
    assert result.counts["phone"] == 1


# --- Email -----------------------------------------------------------------

def test_email_is_redacted():
    result = redact_pii("Gui ve an.nguyen99@gmail.com nhe")
    assert result.text == "Gui ve [EMAIL] nhe"
    assert result.counts["email"] == 1


# --- Số tài khoản / số thẻ -------------------------------------------------

@pytest.mark.parametrize("account", [
    "1234567890123",        # số tài khoản 13 chữ số
    "4111 1111 1111 1111",  # số thẻ có dấu cách
    "4111-1111-1111-1111",  # số thẻ có gạch ngang
])
def test_account_is_redacted(account):
    result = redact_pii(f"Chuyen vao STK {account} ngay")
    assert result.text == "Chuyen vao STK [ACCOUNT] ngay"
    assert result.counts["account"] == 1


# --- Những thứ KHÔNG được che ----------------------------------------------

def test_url_is_kept_even_with_digits():
    # Link là bằng chứng lừa đảo, phải giữ nguyên dù có dãy số dài
    text = "Vao http://vcb-123456789.com/xac-minh de mo khoa"
    assert redact_pii(text).text == text


def test_bare_domain_is_kept():
    text = "Truy cap vietcombank-hotro.com.vn ngay"
    assert redact_pii(text).text == text


def test_money_with_dots_is_kept():
    # Số tiền là thông tin quan trọng để nhận ra lừa đảo, không được che
    text = "Ban da trung thuong 50.000.000d"
    assert redact_pii(text).text == text


def test_short_codes_are_kept():
    # Mã OTP 6 số, năm, giờ: không phải thông tin cá nhân
    text = "Ma OTP 123456 het han luc 10:30 ngay 18/12/2026"
    assert redact_pii(text).text == text


def test_known_limitation_plain_money_is_redacted():
    # GIỚI HẠN ĐÃ BIẾT: số tiền viết liền từ 8 chữ số bị che nhầm.
    # Test này ghi lại hành vi hiện tại; khi sửa được thì đổi test.
    assert redact_pii("Nhan 15000000d").text == "Nhan [ACCOUNT]d"


# --- Tin nhắn có nhiều loại cùng lúc ---------------------------------------

def test_mixed_message():
    text = (
        "Vietcombank: TK 0071000123456 bi khoa. "
        "Goi 0987654321 hoac mail hotro@vcb-help.com, "
        "xac minh tai https://vcb-help.com/otp"
    )
    result = redact_pii(text)

    assert "[ACCOUNT]" in result.text
    assert "[PHONE]" in result.text
    assert "[EMAIL]" in result.text
    assert "https://vcb-help.com/otp" in result.text  # link vẫn còn
    assert "0987654321" not in result.text
    assert result.total == 3


def test_empty_text():
    result = redact_pii("")
    assert result.text == ""
    assert result.total == 0


# --- Hàm phụ tách link -----------------------------------------------------

def test_split_by_urls():
    assert split_by_urls("vao abc.com ngay") == [
        (False, "vao "),
        (True, "abc.com"),
        (False, " ngay"),
    ]


@pytest.mark.parametrize("text, expected_url", [
    ("tải app tại [http://mbfake.com].", "http://mbfake.com"),   # trong ngoặc vuông
    ("vào (https://abc.com/x) nhé", "https://abc.com/x"),          # trong ngoặc tròn
    ("vào https://abc.com/otp.", "https://abc.com/otp"),           # dấu chấm cuối câu
])
def test_split_by_urls_ignores_brackets_and_punctuation(text, expected_url):
    urls = [part for is_url, part in split_by_urls(text) if is_url]
    assert urls == [expected_url]


def test_split_without_url():
    assert split_by_urls("khong co link") == [(False, "khong co link")]


def test_phone_inside_link_path_is_redacted_but_domain_is_kept():
    # Trước khi sửa, số điện thoại trong link bị giữ nguyên (lộ thông tin cá nhân)
    result = redact_pii("Kết bạn zalo.me/0912345678 nhé")
    assert result.text == "Kết bạn zalo.me/[PHONE] nhé"
    assert result.counts["phone"] == 1


def test_split_host_and_path():
    from src.pii import split_host_and_path
    assert split_host_and_path("https://zalo.me/0912345678") == ("https://zalo.me", "/0912345678")
    assert split_host_and_path("abc.com") == ("abc.com", "")
