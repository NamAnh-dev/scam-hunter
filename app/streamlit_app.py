"""Giao diện web Scam Hunter, viết hoàn toàn bằng Python với Streamlit.

Chạy (từ thư mục scam-hunter):
    streamlit run app/streamlit_app.py
Trình duyệt sẽ tự mở http://localhost:8501

Streamlit chạy lại TOÀN BỘ file này mỗi khi người dùng bấm nút hay gõ chữ.
Vì vậy model và database được tạo một lần bằng @st.cache_resource, rồi dùng lại.
"""

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Cho phép "import src..." khi chạy bằng lệnh streamlit từ thư mục scam-hunter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.checker import CheckResult, ScamChecker  # noqa: E402
from src.storage import DB_PATH, Storage  # noqa: E402

EXAMPLES = {
    "Giả ngân hàng": "Tài khoản của quý khách bị tạm khóa, truy cập vcb-xacminh.xyz để mở lại ngay",
    "OTP thật": "Mã OTP của Quý khách là 482913. Tuyệt đối không cung cấp mã này cho bất kỳ ai.",
    "Việc nhẹ lương cao": "Em ơi chị cần người làm nhiệm vụ like video, mỗi nhiệm vụ 50k, ib chị nhé",
}


@st.cache_resource
def get_checker() -> ScamChecker:
    return ScamChecker()


@st.cache_resource
def get_storage() -> Storage:
    # Biến môi trường SCAM_HUNTER_DB cho phép dùng database khác (test dùng file tạm)
    return Storage(os.environ.get("SCAM_HUNTER_DB", DB_PATH))


# ---------------------------------------------------------------------------
# Hiển thị kết quả kiểm tra
# ---------------------------------------------------------------------------

def show_result(result: CheckResult) -> None:
    """Kết luận (màu theo mức độ), danh sách bằng chứng, nhật ký điều tra."""
    headline = f"**{result.verdict_label}** · tổng điểm bằng chứng: {result.total_points}"
    if result.verdict == "lua_dao":
        st.error(headline, icon="🚨")
    elif result.verdict == "chua_chac":
        st.warning(headline, icon="🤔")
    else:
        st.success(headline, icon="✅")

    st.markdown("**Bằng chứng**")
    if not result.evidence:
        st.write("Không tìm thấy dấu hiệu nào.")
    for evidence in result.evidence:
        sign = "🔴 +" if evidence.points > 0 else "🟢 "
        st.markdown(f"{sign}{evidence.points} &nbsp; {evidence.finding}")

    with st.expander(f"Nhật ký điều tra ({len(result.steps)} bước)"):
        for i, step in enumerate(result.steps, start=1):
            st.markdown(f"{i}. {step}")
        st.caption("Tin nhắn sau khi che thông tin cá nhân:")
        st.code(result.clean_text, language=None)


# ---------------------------------------------------------------------------
# Tab 1: Kiểm tra tin nhắn
# ---------------------------------------------------------------------------

def check_tab(checker: ScamChecker, storage: Storage) -> None:
    st.subheader("Dán tin nhắn đáng ngờ vào đây")

    # Nút ví dụ: điền sẵn tin nhắn vào ô nhập
    columns = st.columns(len(EXAMPLES))
    for column, (name, text) in zip(columns, EXAMPLES.items(), strict=True):
        column.button(f"Thử: {name}", on_click=lambda t=text: st.session_state.update(check_text=t))

    text = st.text_area("Tin nhắn", key="check_text", height=120, max_chars=2000)
    if st.button("Kiểm tra", type="primary") and text.strip():
        result = checker.check(text)
        show_result(result)
        # Chỉ lưu khi máy chưa chắc -> người duyệt. Lưu bản đã che thông tin cá nhân.
        if result.needs_review:
            storage.add("check", result.clean_text, result.verdict, result.total_points)
            st.info("Máy chưa chắc, tin này đã được chuyển vào hàng chờ duyệt.")


# ---------------------------------------------------------------------------
# Tab 2: Trò chơi "Lừa được AI không?"
# ---------------------------------------------------------------------------

def game_tab(checker: ScamChecker, storage: Storage) -> None:
    st.subheader("Viết một tin nhắn lừa đảo và thử qua mặt AI")
    st.caption("Nếu AI không nhận ra, bạn được 1 điểm sau khi trọng tài xác nhận "
               "tin của bạn đúng là lừa đảo. "
               "Tin nhắn được lưu (đã che SĐT, email) để giúp AI giỏi hơn. **Đừng dùng thông tin thật.**")

    player = st.text_input("Biệt danh", max_chars=30)
    text = st.text_area("Tin nhắn lừa đảo của bạn", key="game_text", height=120, max_chars=2000)

    if st.button("Thử thách AI", type="primary"):
        if not player.strip() or len(text.strip()) < 5:
            st.error("Nhập biệt danh và một tin nhắn (ít nhất 5 ký tự) nhé.")
        else:
            result = checker.check(text)
            caught = result.verdict == "lua_dao"
            storage.add("game", result.clean_text, result.verdict, result.total_points,
                        status="caught" if caught else "pending", player=player.strip())
            if caught:
                st.error("AI đã bắt được tin nhắn của bạn! Thử lại cách khác xem.")
            else:
                st.success("Bạn đã qua mặt được AI! Tin nhắn đang chờ trọng tài duyệt để tính điểm.")
                st.balloons()
            show_result(result)

    st.markdown("### 🏆 Bảng xếp hạng")
    board = pd.DataFrame(storage.leaderboard())
    if board.empty:
        st.write("Chưa có ai chơi. Bạn là người đầu tiên!")
    else:
        board.columns = ["Người chơi", "Lừa được AI", "Chờ duyệt", "Bị AI bắt", "Lượt chơi"]
        st.dataframe(board, hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
# Tab 3: Hàng chờ duyệt (human-in-the-loop)
# ---------------------------------------------------------------------------

def review_tab(storage: Storage) -> None:
    st.subheader("Hàng chờ duyệt")
    st.caption("Các tin máy chưa chắc, và các tin trong trò chơi đã qua mặt AI. "
               "Quyết định của bạn được lưu làm nhãn để train lại model sau này.")

    items = storage.pending()
    st.write(f"Đang chờ: **{len(items)}** tin")
    if not items:
        st.write("Không có tin nào đang chờ. 🎉")

    for item in items:
        with st.container(border=True):
            origin = f"Trò chơi ({item['player']})" if item["source"] == "game" else "Kiểm tra"
            st.caption(f"#{item['id']} · {origin} · máy kết luận: {item['verdict']} "
                       f"({item['total_points']} điểm)")
            st.write(item["text"])
            left, right = st.columns(2)
            if left.button("Đúng là lừa đảo", key=f"scam-{item['id']}", type="primary"):
                storage.resolve(item["id"], is_scam=True)
                st.rerun()
            if right.button("Không phải lừa đảo", key=f"ok-{item['id']}"):
                storage.resolve(item["id"], is_scam=False)
                st.rerun()

    labelled = storage.export_labelled()
    if labelled:
        st.download_button("Tải các tin đã duyệt (CSV)", pd.DataFrame(labelled).to_csv(index=False),
                           file_name="tin_da_duyet.csv", mime="text/csv")


# ---------------------------------------------------------------------------
# Trang chính
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Scam Hunter", page_icon="🛡️", layout="centered")
    st.title("🛡️ Scam Hunter")
    st.caption("Kiểm tra tin nhắn lừa đảo bằng AI. Thông tin cá nhân được che trước khi xử lý.")

    checker, storage = get_checker(), get_storage()
    tab_check, tab_game, tab_review = st.tabs(["Kiểm tra tin nhắn", "Lừa được AI không?", "Hàng chờ duyệt"])

    with tab_check:
        check_tab(checker, storage)
    with tab_game:
        game_tab(checker, storage)
    with tab_review:
        review_tab(storage)


main()
