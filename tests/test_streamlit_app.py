"""Test giao diện Streamlit bằng AppTest: chạy app không cần trình duyệt, bấm nút bằng code.

Cần model thật trong models/ (không có trên GitHub), nên tự bỏ qua nếu chưa train.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.checker import TEXT_MODEL_PATH, URL_MODEL_PATH

APP_FILE = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")

pytestmark = pytest.mark.skipif(
    not (TEXT_MODEL_PATH.exists() and URL_MODEL_PATH.exists()),
    reason="Chưa có model trong models/ (chạy src.train_text và src.train_url trước)",
)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("SCAM_HUNTER_DB", str(tmp_path / "test.db"))   # không đụng database thật
    at = AppTest.from_file(APP_FILE, default_timeout=60)
    at.run()
    assert not at.exception
    return at


def test_app_starts_with_three_tabs(app):
    assert [tab.label for tab in app.tabs] == ["Kiểm tra tin nhắn", "Lừa được AI không?", "Hàng chờ duyệt"]


def test_check_tab_flags_fake_bank_message(app):
    app.text_area(key="check_text").input("Tài khoản bị tạm khóa, vào vcb-xacminh.xyz mở lại ngay")
    app.button[3].click().run()   # nút thứ 4 là "Kiểm tra" (3 nút đầu là ví dụ)
    assert not app.exception
    assert any("Lừa đảo" in error.value for error in app.error)


def test_game_then_review_gives_a_point(app):
    app.text_input[0].input("tester")
    app.text_area(key="game_text").input("Shop tri ân, tặng bạn voucher 500k, ib mình gửi link nhận nhé")
    next(b for b in app.button if b.label == "Thử thách AI").click().run()
    assert any("qua mặt" in s.value for s in app.success)

    # Trọng tài duyệt "Đúng là lừa đảo"
    next(b for b in app.button if b.label == "Đúng là lừa đảo").click().run()
    assert not app.exception
    assert any("Không có tin nào đang chờ" in m.value for m in app.markdown)
