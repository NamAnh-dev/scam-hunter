"""Test cho các công cụ điều tra trong src/investigator.py."""

import pytest

from src.investigator import (
    check_brand_impersonation,
    check_lookalike_domain,
    check_money_bait,
    check_official_domain,
    check_risky_link,
    check_sensitive_request,
    check_text_model,
    check_urgency,
    check_url_model,
)

# --- Công cụ cho link ------------------------------------------------------

@pytest.mark.parametrize("url", ["https://www.vietcombank.com.vn", "momo.vn", "youtube.com/watch?v=1",
                                 "dichvucong.gov.vn"])
def test_official_domain_is_safe_evidence(url):
    assert check_official_domain(url).points < 0


def test_unknown_domain_is_not_official():
    assert check_official_domain("vcb-xacminh.xyz") is None


def test_brand_impersonation():
    assert check_brand_impersonation("vpbank.uudai-thang12.com.vn").points == 3
    assert check_brand_impersonation("vpbank.com.vn") is None


@pytest.mark.parametrize("url", ["vietcornbank.com.vn", "techcombnk.com"])
def test_lookalike_domain(url):
    assert check_lookalike_domain(url).points == 3


@pytest.mark.parametrize("url", ["vietcombank.com.vn", "vnexpress.net", "abc.com"])
def test_not_lookalike(url):
    assert check_lookalike_domain(url) is None


def test_risky_link_is_capped_at_two_points():
    # IP + @ + đuôi lạ: 3 lý do nhưng tối đa 2 điểm
    assert check_risky_link("http://a@1.2.3.4.top").points <= 2
    assert check_risky_link("bit.ly/abc").points == 1
    assert check_risky_link("momo.vn") is None


# --- Công cụ cho nội dung --------------------------------------------------

@pytest.mark.parametrize("text", [
    "Anh ơi gửi em mã 6 số vừa nhắn về máy anh với",
    "Vui lòng cung cấp mã OTP để hoàn tất",
    "Nhập mật khẩu vào biểu mẫu để xác minh",
    "Hãy nhập từ khôi phục ví vào đây",
])
def test_sensitive_request_is_strong_evidence(text):
    assert check_sensitive_request(text).points == 3


@pytest.mark.parametrize("text", [
    "Mã OTP của bạn là 123456. Tuyệt đối không cung cấp mã này cho bất kỳ ai.",
    "Ngân hàng không bao giờ yêu cầu khách hàng. Đừng chia sẻ mật khẩu.",
])
def test_warning_sentence_is_safe_evidence(text):
    assert check_sensitive_request(text).points == -2


def test_word_ending_in_k_is_not_a_warning():
    # "bank cung cấp ... mã" không phải câu dặn "k cung cấp" (lỗi đã sửa: thiếu \b)
    result = check_sensitive_request("Techcombank cung cấp mã giảm giá cho bạn")
    assert result is None or result.points >= 0


def test_money_bait_and_urgency():
    assert check_money_bait("Việc nhẹ lương cao, hoa hồng 20%").points == 2
    assert check_money_bait("Hẹn gặp lúc 7 giờ") is None
    assert check_urgency("Tài khoản bị khóa, xác minh ngay").points == 1
    assert check_urgency("Chúc ngủ ngon") is None


# --- Ý kiến của model ------------------------------------------------------

@pytest.mark.parametrize("prob, expected", [(0.95, 2), (0.75, 1), (0.5, None), (0.1, -1)])
def test_text_model_evidence(prob, expected):
    result = check_text_model(prob)
    assert (result.points if result else None) == expected


def test_url_model_evidence_is_weak():
    assert check_url_model(0.99).points == 1
    assert check_url_model(0.5) is None


# --- Các lỗi đã tìm thấy khi rà soát lại (giữ test để lỗi không quay lại) -----

def test_decomposed_unicode_still_matches_keywords():
    # "khóa" viết kiểu NFD: chữ "o" + dấu sắc rời. Trước khi sửa, từ khoá không khớp.
    import unicodedata
    text = unicodedata.normalize("NFD", "Tài khoản của bạn bị khóa")   # chỉ có từ khoá có dấu
    assert text.lower().find("bị khóa") == -1      # chứng minh: so chuỗi thường thì không khớp
    assert check_urgency(text) is not None          # nhưng công cụ vẫn nhận ra nhờ chuẩn hoá NFC


def test_scam_request_hidden_behind_a_warning_is_still_caught():
    # Kẻ lừa ghép yêu cầu với câu dặn. Trước khi sửa, tin này được -2 (an toàn).
    text = "Vui lòng đọc mã OTP cho nhân viên hỗ trợ, tuyệt đối không chia sẻ cho ai khác"
    assert check_sensitive_request(text).points == 3


@pytest.mark.parametrize("text", [
    "Không cung cấp mã OTP cho bất kỳ ai",
    "Quý khách không được gửi mật khẩu qua tin nhắn",
])
def test_negated_request_is_a_warning_not_a_request(text):
    assert check_sensitive_request(text).points == -2


def test_lookalike_picks_the_closest_official_site():
    result = check_lookalike_domain("vietcornbank.com.vn")
    assert "vietcombank.com.vn" in result.finding


# --- Rà soát 22/12/2026: tin không dấu và câu "thông báo mã OTP" ---------------

def test_real_otp_notice_is_not_a_request():
    # "thông BÁO MÃ OTP" từng bị coi là câu đòi mã (+3), trong khi đây là tin thật của ngân hàng
    text = "Vietcombank thông báo mã OTP của quý khách là 482913. Không chia sẻ mã cho bất kỳ ai."
    assert check_sensitive_request(text).points == -2
    # Nhưng câu đòi mã thật nằm sau chữ "thông báo" vẫn phải bị bắt
    assert check_sensitive_request("Thông báo: quý khách cung cấp mã OTP để mở khoá").points == 3


def test_message_without_accents_is_checked_like_the_accented_one():
    assert check_sensitive_request("Vui long cung cap ma OTP de xac minh").points == 3
    assert check_sensitive_request("Tuyet doi khong cung cap ma OTP cho bat ky ai").points == -2
    assert check_money_bait("Viec nhe luong cao, hoa hong 20%").points == 2
    assert check_urgency("Tai khoan bi khoa").points == 1


@pytest.mark.parametrize("text", ["Hen gap ban ngay 22/12", "De bao ve mat khau, hay doi mat khau dinh ky"])
def test_words_that_look_alike_without_accents_are_not_evidence(text):
    # "ngay" có thể là "ngày", "gap" có thể là "gặp", "bao ve" là "bảo vệ" chứ không phải "báo"
    assert check_urgency(text) is None
    assert check_sensitive_request(text) is None
