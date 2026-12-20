"""Test cho src/messages.py và src/text_model.py (dùng dữ liệu giả, không cần tải gì)."""

import json

import pandas as pd
import pytest

from src.messages import load_real_reviews, load_vnphish
from src.text_model import (
    build_text_model,
    has_link,
    keyword_score,
    normalize_text,
    scam_probability,
)

# --- Chuẩn hoá văn bản -----------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("Gọi 09xx.xxx.xxx ngay", "gọi [PHONE] ngay"),
    ("Hotline 1800.xxxx", "hotline [PHONE]"),
    ("Gọi 09xxxxxxxx.", "gọi [PHONE]."),             # giữ dấu chấm cuối câu
    ("Nhận 5.000.000đ", "nhận [MONEY]"),
    ("Số dư 5,000,000 VND", "số dư [MONEY]"),
    ("Mã OTP 123456 năm 2026", "mã otp 123456 năm 2026"),  # không phải số tiền
    ("xxx là chữ thường", "xxx là chữ thường"),      # không có chữ số thì không phải SĐT
])
def test_normalize_text(text, expected):
    assert normalize_text(text) == expected


# --- Luật đơn giản ---------------------------------------------------------

def test_has_link():
    assert list(has_link(["vào http://abc.com", "không có gì", "xem abc.vn"])) == [1, 0, 1]


def test_keyword_score_counts_keywords():
    scores = keyword_score(["Nhập mã OTP để xác minh", "Chúc ngủ ngon"])
    assert scores[0] == 2
    assert scores[1] == 0


# --- Model ----------------------------------------------------------------

TRAIN_TEXTS = [
    "Tài khoản của bạn bị khóa, bấm link để xác minh OTP",
    "Ngân hàng thông báo: nhập mật khẩu tại link để mở khóa",
    "Việc nhẹ lương cao, làm nhiệm vụ nhận hoa hồng mỗi ngày",
    "Tuyển cộng tác viên làm nhiệm vụ, hoa hồng hấp dẫn",
    "Anh/chị gửi giúp em mã khôi phục ví với ạ",
    "Anh/chị cho em xin mã xác nhận Zalo nhé",
    "Tối nay đi ăn lẩu không, nhớ mang áo mưa",
    "Hàng giao nhanh, đóng gói cẩn thận, rất hài lòng",
]
TRAIN_LABELS = [
    "bank_impersonation", "bank_impersonation",
    "task_scam", "task_scam",
    "zalo_social_engineering", "zalo_social_engineering",
    "benign", "benign",
]


def test_model_trains_and_scores_between_0_and_1():
    model = build_text_model().fit(TRAIN_TEXTS, TRAIN_LABELS)
    probs = scam_probability(model, ["bấm link xác minh OTP", "đi ăn lẩu không"])
    assert ((probs >= 0) & (probs <= 1)).all()
    assert probs[0] > probs[1]   # câu có dấu hiệu lừa đảo phải bị nghi hơn


# --- Đọc dữ liệu (file giả) ------------------------------------------------

def write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


@pytest.fixture
def fake_vnphish(tmp_path):
    for split in ["train", "validation", "test"]:
        write_jsonl(tmp_path / f"{split}.jsonl", [
            {"text": "Gọi 0912345678 để mở khóa", "label": "bank_impersonation",
             "source": "synthetic_claude"},
            {"text": "Hẹn gặp lúc 7 giờ", "label": "benign", "source": "synthetic_openai_compatible"},
        ])
    write_jsonl(tmp_path / "judge_scores.jsonl", [
        {"split": s, "row_index": i, "judge_pass": i == 0}
        for s in ["train", "validation", "test"] for i in range(2)
    ])
    return tmp_path


def test_load_vnphish(fake_vnphish):
    df = load_vnphish(fake_vnphish)

    assert len(df) == 6
    assert list(df["is_scam"][:2]) == [1, 0]
    assert "0912345678" not in " ".join(df["text"])   # số điện thoại đã bị che
    assert df["judge_pass"].tolist()[:2] == [True, False]


def test_load_real_reviews_keeps_only_normal_reviews(tmp_path):
    path = tmp_path / "reviews.csv"
    pd.DataFrame({
        "type": ["test", "test", "train"],
        "Comment": ["Hàng tốt", "SPAM SPAM", "Giao nhanh"],
        "Label": [0, 1, 0],
    }).to_csv(path, index=False)

    assert load_real_reviews(path, split="test") == ["Hàng tốt"]
    assert load_real_reviews(path, split="train", n=5) == ["Giao nhanh"]


# --- Regression: lỗi "đường tắt xxx" không được quay lại --------------------------
# Bản public của VNPhish che SĐT bằng chữ x (gần như chỉ ở tin lừa đảo), nên model v1 học "có xxx = lừa đảo".
# Trong quy trình thật, tin nhắn qua redact_pii (che SĐT thật) rồi mới normalize_text: số đã che và số thật
# phải ra CÙNG một token, nếu không model lại phân biệt được "tin từ bộ dữ liệu" với "tin người dùng dán vào".

@pytest.mark.parametrize("masked, real", [
    ("Gọi 09xx.xxx.xxx ngay", "Gọi 0912.345.678 ngay"),
    ("Gọi 09xxxxxxxx.", "Gọi 0912345678."),
    ("Liên hệ 09xx xxx xxx để nhận quà", "Liên hệ 0912 345 678 để nhận quà"),
])
def test_masked_and_real_phone_numbers_look_the_same_to_the_model(masked, real):
    from src.pii import redact_pii

    def pipeline(text):
        return normalize_text(redact_pii(text).text)

    assert pipeline(masked) == pipeline(real)
