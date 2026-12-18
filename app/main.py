"""API của Scam Hunter (FastAPI), để chương trình khác gọi vào. Giao diện người dùng ở app/streamlit_app.py.

Chạy (từ thư mục scam-hunter):
    uvicorn app.main:build_default_app --factory
rồi mở http://127.0.0.1:8000/docs để thử từng API ngay trên trình duyệt

Các API:
    POST /api/check              kiểm tra một tin nhắn
    POST /api/game               trò chơi "Lừa được AI không?"
    GET  /api/leaderboard        bảng xếp hạng
    GET  /api/reviews            hàng chờ người duyệt
    POST /api/reviews/{id}       người duyệt ra quyết định
    GET  /api/labelled           tải các tin đã duyệt (để train lại sau này)

Dùng hàm create_app(checker, storage) để test có thể truyền model giả và database tạm.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.checker import ScamChecker
from src.storage import Storage

# --- Dữ liệu gửi lên (pydantic tự kiểm tra độ dài, kiểu dữ liệu) ---------------

class CheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class GameRequest(BaseModel):
    player: str = Field(min_length=1, max_length=30)
    text: str = Field(min_length=5, max_length=2000)


class ReviewDecision(BaseModel):
    is_scam: bool


# --- Tạo app ----------------------------------------------------------------

def create_app(checker: ScamChecker, storage: Storage) -> FastAPI:
    app = FastAPI(title="Scam Hunter", description="Kiểm tra tin nhắn lừa đảo cho người Việt")

    @app.post("/api/check")
    def check(request: CheckRequest):
        result = checker.check(request.text)
        response = result.to_dict()
        # Chỉ lưu khi máy "chưa chắc" -> cần người duyệt. Lưu bản đã che thông tin cá nhân.
        if result.needs_review:
            response["review_id"] = storage.add("check", result.clean_text, result.verdict,
                                                result.total_points)
        return response

    @app.post("/api/game")
    def game(request: GameRequest):
        """Người chơi viết một tin lừa đảo. Nếu AI không kết luận "lừa đảo" -> người chơi lừa được AI,
        nhưng chỉ được tính điểm sau khi người duyệt xác nhận đó đúng là tin lừa đảo."""
        result = checker.check(request.text)
        player = request.player.strip()
        caught = result.verdict == "lua_dao"
        status = "caught" if caught else "pending"
        storage.add("game", result.clean_text, result.verdict, result.total_points,
                    status=status, player=player)

        message = ("AI đã bắt được tin nhắn của bạn! Thử lại cách khác xem." if caught else
                   "Bạn đã qua mặt được AI! Tin nhắn đang chờ trọng tài duyệt để tính điểm.")
        return {**result.to_dict(), "fooled": not caught, "message": message}

    @app.get("/api/leaderboard")
    def leaderboard():
        return storage.leaderboard()

    @app.get("/api/reviews")
    def reviews():
        return storage.pending()

    @app.post("/api/reviews/{item_id}")
    def review(item_id: int, decision: ReviewDecision):
        item = storage.resolve(item_id, decision.is_scam)
        if item is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tin đang chờ duyệt với id này")
        return item

    @app.get("/api/labelled")
    def labelled():
        return storage.export_labelled()

    return app


def build_default_app() -> FastAPI:
    """App thật: nạp model từ models/, database ở data/app.db.

    uvicorn gọi hàm này nhờ cờ --factory, nên việc import file (ví dụ khi chạy test)
    không tự nạp model hay tạo database.
    """
    return create_app(ScamChecker(), Storage())
