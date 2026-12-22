"""Test cho bộ kiểm tra gộp, lưu trữ và API. Dùng model giả nên không cần file trong models/."""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from src.checker import ScamChecker, decide
from src.storage import Storage


class FakeModel:
    """Model giả: luôn trả về cùng một xác suất lừa đảo."""

    classes_ = np.array(["bank_impersonation", "benign"])

    def __init__(self, scam_probability: float):
        self.p = scam_probability

    def predict_proba(self, rows):
        # Cột 0 = lừa đảo, cột 1 = benign (khớp với classes_ ở trên)
        return np.array([[self.p, 1 - self.p]] * len(rows))


def make_checker(text_p=0.5, url_p=0.5) -> ScamChecker:
    return ScamChecker(text_model=FakeModel(text_p), url_model=FakeModel(url_p))


# --- Kết luận --------------------------------------------------------------

@pytest.mark.parametrize("points, verdict", [(5, "lua_dao"), (3, "lua_dao"), (2, "chua_chac"),
                                             (1, "chua_chac"), (0, "an_toan"), (-2, "an_toan")])
def test_decide(points, verdict):
    assert decide(points) == verdict


# --- Bộ kiểm tra gộp -------------------------------------------------------

def test_checker_flags_fake_bank_link():
    result = make_checker().check("Tài khoản bị khóa, vào vcb-xacminh.xyz xác minh ngay")
    assert result.verdict == "lua_dao"
    tools = {e.tool for e in result.evidence}
    assert {"brand_impersonation", "risky_link", "urgency"} <= tools
    assert result.links[0]["url"] == "vcb-xacminh.xyz"


def test_checker_trusts_real_otp_message():
    result = make_checker(text_p=0.1).check("Mã OTP là 123456. Tuyệt đối không cung cấp mã này cho ai.")
    assert result.verdict == "an_toan"


def test_checker_redacts_phone_before_anything_else():
    result = make_checker().check("Gọi 0912345678 nhé")
    assert "0912345678" not in result.clean_text
    assert "0912345678" not in str(result.to_dict())


def test_checker_handles_weird_link():
    # Link trong ngoặc vuông từng làm chương trình bị lỗi
    result = make_checker().check("Tải app tại [http://mbfakeapp.com]")
    assert result.links[0]["url"] == "http://mbfakeapp.com"


# --- Lưu trữ ---------------------------------------------------------------

def test_storage_review_flow():
    storage = Storage(":memory:")
    item_id = storage.add("game", "tin lừa", "an_toan", 0, player="An")
    assert len(storage.pending()) == 1

    item = storage.resolve(item_id, is_scam=True)
    assert item["status"] == "scam"
    assert storage.pending() == []
    assert storage.resolve(item_id, is_scam=False) is None   # đã duyệt rồi thì không duyệt lại
    assert storage.leaderboard()[0] == {"player": "An", "fooled": 1, "waiting": 0, "caught": 0, "attempts": 1}
    assert storage.export_labelled() == [{"source": "game", "text": "tin lừa", "status": "scam"}]


# --- API -------------------------------------------------------------------

@pytest.fixture
def client():
    return TestClient(create_app(make_checker(), Storage(":memory:")))


def test_api_check(client):
    response = client.post("/api/check", json={"text": "Vào vcb-xacminh.xyz ngay"})
    assert response.status_code == 200
    assert response.json()["verdict"] == "lua_dao"


def test_api_check_rejects_empty_text(client):
    assert client.post("/api/check", json={"text": ""}).status_code == 422


def test_api_uncertain_message_goes_to_review(client):
    # Chỉ có mồi tiền (+2) -> "chưa chắc" -> vào hàng chờ duyệt
    response = client.post("/api/check", json={"text": "Tuyển người làm nhiệm vụ online"}).json()
    assert response["verdict"] == "chua_chac"
    assert client.get("/api/reviews").json()[0]["id"] == response["review_id"]


def test_api_game_and_leaderboard(client):
    caught = client.post("/api/game", json={"player": "Bình", "text": "Vào vcb-xacminh.xyz ngay"}).json()
    fooled = client.post("/api/game", json={"player": "Bình", "text": "Hello bạn, khoẻ không?"}).json()
    assert caught["fooled"] is False
    assert fooled["fooled"] is True

    # Lừa được AI nhưng chưa được duyệt thì chưa có điểm
    board = client.get("/api/leaderboard").json()
    assert board[0]["fooled"] == 0 and board[0]["waiting"] == 1

    # Trọng tài xác nhận -> có điểm
    item_id = client.get("/api/reviews").json()[0]["id"]
    assert client.post(f"/api/reviews/{item_id}", json={"is_scam": True}).status_code == 200
    assert client.get("/api/leaderboard").json()[0]["fooled"] == 1


def test_api_review_unknown_id(client):
    assert client.post("/api/reviews/999", json={"is_scam": True}).status_code == 404


def test_api_docs_are_served(client):
    assert client.get("/docs").status_code == 200


# --- Các lỗi đã tìm thấy khi rà soát lại -------------------------------------

def test_same_link_repeated_is_counted_once():
    one = make_checker().check("Vào vcb-otp.xyz")
    three = make_checker().check("Vào vcb-otp.xyz, vcb-otp.xyz, vcb-otp.xyz")
    assert three.total_points == one.total_points
    assert len(three.links) == 1


def test_each_tool_counts_once_across_different_links():
    result = make_checker().check("Xem a1.xyz và b2.top và c3.click")
    tools = [e.tool for e in result.evidence]
    assert tools.count("risky_link") == 1


def test_checker_never_crashes_on_strange_input():
    checker = make_checker()
    weird_inputs = ["   ", "😀😀😀", "http://", "[[[]]]", "a" * 5000, "0" * 50, "....com", "http://[::1]/x",
                    "\n\n\t", "SELECT * FROM items; --", "<script>alert(1)</script>"]
    for text in weird_inputs:
        result = checker.check(text)
        assert result.verdict in {"lua_dao", "chua_chac", "an_toan"}


def test_storage_is_safe_with_many_threads():
    import threading

    storage = Storage(":memory:")
    errors = []

    def add_many():
        try:
            for _ in range(50):
                storage.add("game", "tin", "an_toan", 0, player="P")
        except Exception as error:   # ghi lại lỗi để kiểm tra bên dưới
            errors.append(error)

    threads = [threading.Thread(target=add_many) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert storage.leaderboard()[0]["attempts"] == 200


def test_scam_link_hidden_behind_five_official_links_is_still_checked():
    from src.checker import pick_links
    official = ["google.com", "youtube.com", "facebook.com", "tiki.vn", "github.com"]
    links, skipped = pick_links([*official, "vietcombank-xacminh.top"])
    assert links[0] == "vietcombank-xacminh.top" and skipped == 1


def test_message_with_unchecked_links_is_never_called_safe():
    from src.checker import decide
    assert decide(0) == "an_toan"
    assert decide(0, skipped_links=1) == "chua_chac"
