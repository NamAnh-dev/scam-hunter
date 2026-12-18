"""Lưu hàng chờ người duyệt và kết quả trò chơi vào SQLite (một file, có sẵn trong Python).

Một bảng duy nhất `items`, mỗi dòng là một tin nhắn cần lưu:
    source = "check" : tin người dùng kiểm tra mà máy "chưa chắc" -> chờ người duyệt
    source = "game"  : tin người chơi viết để thử lừa AI

    status = "pending"  : đang chờ người duyệt
             "scam"     : người duyệt xác nhận là lừa đảo
             "not_scam" : người duyệt xác nhận không phải lừa đảo
             "caught"   : (trò chơi) AI đã bắt được ngay, không cần duyệt

Chỉ lưu tin ĐÃ CHE thông tin cá nhân. Tin "an toàn" hay "lừa đảo" rõ ràng ở phần kiểm tra thì không lưu.
"""

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "app.db"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    source       TEXT NOT NULL,
    player       TEXT,
    text         TEXT NOT NULL,
    verdict      TEXT NOT NULL,
    total_points INTEGER NOT NULL,
    status       TEXT NOT NULL,
    reviewed_at  TEXT
)
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Storage:
    def __init__(self, path: Path | str = DB_PATH):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: FastAPI có thể gọi từ nhiều luồng khác nhau
        self.conn = sqlite3.connect(path, check_same_thread=False)
        # Nhiều người dùng web cùng lúc = nhiều luồng dùng chung 1 kết nối.
        # Khoá (lock) bắt các luồng xếp hàng, mỗi lúc chỉ một luồng đọc/ghi.
        self.lock = threading.Lock()
        self.conn.row_factory = sqlite3.Row   # đọc ra dạng dict thay vì tuple
        self.conn.execute(CREATE_TABLE)
        self.conn.commit()

    def add(self, source: str, text: str, verdict: str, total_points: int,
            status: str = "pending", player: str | None = None) -> int:
        """Thêm một tin, trả về id."""
        with self.lock:
            cursor = self.conn.execute(
                "INSERT INTO items (created_at, source, player, text, verdict, total_points, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now(), source, player, text, verdict, total_points, status),
            )
            self.conn.commit()
            return cursor.lastrowid

    def pending(self, limit: int = 50) -> list[dict]:
        """Các tin đang chờ duyệt, cũ nhất lên trước."""
        with self.lock:
            rows = self.conn.execute(
                "SELECT * FROM items WHERE status = 'pending' ORDER BY id LIMIT ?", (limit,))
            return [dict(row) for row in rows]

    def resolve(self, item_id: int, is_scam: bool) -> dict | None:
        """Người duyệt ra quyết định. Trả về tin sau khi cập nhật, hoặc None nếu không tìm thấy."""
        status = "scam" if is_scam else "not_scam"
        with self.lock:
            cursor = self.conn.execute(
                "UPDATE items SET status = ?, reviewed_at = ? WHERE id = ? AND status = 'pending'",
                (status, now(), item_id),
            )
            self.conn.commit()
            if cursor.rowcount == 0:
                return None
            return dict(self.conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())

    def leaderboard(self, limit: int = 10) -> list[dict]:
        """Bảng xếp hạng trò chơi: ai lừa được AI nhiều nhất (đã được người duyệt xác nhận)."""
        query = """
            SELECT player,
                   SUM(status = 'scam')    AS fooled,
                   SUM(status = 'pending') AS waiting,
                   SUM(status = 'caught')  AS caught,
                   COUNT(*)                AS attempts
            FROM items
            WHERE source = 'game'
            GROUP BY player
            ORDER BY fooled DESC, attempts ASC
            LIMIT ?
        """
        with self.lock:
            rows = self.conn.execute(query, (limit,))
            return [dict(row) for row in rows]

    def export_labelled(self) -> list[dict]:
        """Các tin đã có nhãn từ người duyệt: dùng làm dữ liệu train / test đối kháng sau này."""
        with self.lock:
            rows = self.conn.execute(
                "SELECT source, text, status FROM items WHERE status IN ('scam', 'not_scam') ORDER BY id")
            return [dict(row) for row in rows]
