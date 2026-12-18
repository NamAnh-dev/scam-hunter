"""Bộ kiểm tra tin nhắn: gộp 2 model và các công cụ điều tra thành một kết luận.

Các bước, mỗi bước được ghi lại để người dùng thấy máy đã làm gì (giống "nhật ký điều tra"):

    1. Che thông tin cá nhân (số điện thoại, email, số tài khoản)
    2. Model tin nhắn chấm điểm nội dung
    3. Tìm các đường link; với mỗi link: model link chấm điểm + 4 công cụ điều tra link
    4. 3 công cụ điều tra nội dung (đòi mã OTP? mồi tiền? hối thúc?)
    5. Cộng điểm bằng chứng -> kết luận

Kết luận:
    tổng điểm >= 3  -> "lua_dao"   (lừa đảo)
    tổng điểm <= 0  -> "an_toan"   (có vẻ an toàn)
    còn lại         -> "chua_chac" (chưa chắc -> chuyển người duyệt)
"""

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import joblib

from src.data import MODEL_FEATURES, strip_scheme_and_www
from src.investigator import (
    LINK_TOOLS,
    TEXT_TOOLS,
    Evidence,
    check_text_model,
    check_url_model,
)
from src.pii import redact_pii, split_by_urls
from src.text_model import scam_probability
from src.url_features import extract_many

# Đường dẫn tính từ thư mục scam-hunter, để chạy app từ thư mục nào cũng được
PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEXT_MODEL_PATH = PROJECT_ROOT / "models" / "text_model.joblib"
URL_MODEL_PATH = PROJECT_ROOT / "models" / "url_model.joblib"

SCAM_POINTS = 3
SAFE_POINTS = 0
MAX_LINKS = 5   # chỉ điều tra tối đa 5 link khác nhau, để tin nhắn dài không làm app chậm

VERDICT_LABELS = {
    "lua_dao": "Lừa đảo",
    "chua_chac": "Chưa chắc – cần người duyệt",
    "an_toan": "Có vẻ an toàn",
}


@dataclass
class CheckResult:
    """Kết quả kiểm tra một tin nhắn."""

    clean_text: str                                  # tin nhắn đã che thông tin cá nhân
    verdict: str                                     # lua_dao / chua_chac / an_toan
    total_points: int
    text_probability: float
    links: list[dict] = field(default_factory=list)  # [{"url":..., "model_probability":...}]
    evidence: list[Evidence] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)

    @property
    def verdict_label(self) -> str:
        return VERDICT_LABELS[self.verdict]

    @property
    def needs_review(self) -> bool:
        return self.verdict == "chua_chac"

    def to_dict(self) -> dict:
        """Chuyển sang dict để trả về qua API (JSON)."""
        return {
            "clean_text": self.clean_text,
            "verdict": self.verdict,
            "verdict_label": self.verdict_label,
            "needs_review": self.needs_review,
            "total_points": self.total_points,
            "text_probability": round(self.text_probability, 3),
            "links": self.links,
            "evidence": [vars(e) for e in self.evidence],
            "steps": self.steps,
        }


def strongest_per_tool(evidence: list[Evidence]) -> list[Evidence]:
    """Mỗi công cụ chỉ được tính MỘT lần: giữ bằng chứng có điểm cao nhất của công cụ đó.

    Vì sao? Nếu tin nhắn có 3 link lạ, công cụ "risky_link" sẽ tìm thấy 3 lần.
    Cộng cả 3 thì một dấu hiệu yếu bị thổi phồng thành dấu hiệu mạnh.
    """
    strongest: dict[str, Evidence] = {}
    for e in evidence:
        if e.tool not in strongest or e.points > strongest[e.tool].points:
            strongest[e.tool] = e
    return list(strongest.values())


def decide(total_points: int) -> str:
    """Từ tổng điểm bằng chứng ra kết luận."""
    if total_points >= SCAM_POINTS:
        return "lua_dao"
    if total_points <= SAFE_POINTS:
        return "an_toan"
    return "chua_chac"


class ScamChecker:
    """Nạp 2 model một lần, rồi kiểm tra bao nhiêu tin nhắn cũng được."""

    def __init__(self, text_model=None, url_model=None):
        # Cho phép truyền model vào (để test), nếu không thì đọc từ thư mục models/
        if text_model is None:
            text_model = joblib.load(TEXT_MODEL_PATH)["model"]
        if url_model is None:
            url_model = joblib.load(URL_MODEL_PATH)["model"]
        self.text_model = text_model
        self.url_model = url_model

    def check(self, text: str) -> CheckResult:
        steps, evidence = [], []

        # Bước 1: chuẩn hoá Unicode (xem prepare_text trong investigator.py), che thông tin cá nhân
        text = unicodedata.normalize("NFC", text)
        redaction = redact_pii(text)
        clean_text = redaction.text
        steps.append(f"Che thông tin cá nhân: {redaction.total} chỗ "
                     f"({redaction.counts['phone']} SĐT, {redaction.counts['email']} email, "
                     f"{redaction.counts['account']} số tài khoản)")

        # Bước 2: model tin nhắn
        text_probability = float(scam_probability(self.text_model, [clean_text])[0])
        steps.append(f"Model tin nhắn chấm {text_probability:.0%} khả năng lừa đảo")
        evidence.append(check_text_model(text_probability))

        # Bước 3: từng đường link
        all_urls = [part for is_url, part in split_by_urls(clean_text) if is_url]
        urls = list(dict.fromkeys(all_urls))[:MAX_LINKS]   # bỏ link trùng, giữ thứ tự xuất hiện
        links = []
        steps.append(f"Tìm thấy {len(urls)} đường link khác nhau")
        for url in urls:
            probability = self.url_probability(url)
            links.append({"url": url, "model_probability": round(probability, 3)})
            evidence.append(check_url_model(probability))
            evidence.extend(tool(url) for tool in LINK_TOOLS)
            steps.append(f"Điều tra link {url}: model link chấm {probability:.0%}, "
                         f"chạy {len(LINK_TOOLS)} công cụ kiểm tra")

        # Bước 4: công cụ điều tra nội dung
        evidence.extend(tool(clean_text) for tool in TEXT_TOOLS)
        steps.append(f"Chạy {len(TEXT_TOOLS)} công cụ kiểm tra nội dung")

        # Bước 5: cộng điểm, kết luận
        evidence = [e for e in evidence if e is not None]   # bỏ các công cụ không tìm thấy gì
        evidence = strongest_per_tool(evidence)
        total = sum(e.points for e in evidence)
        verdict = decide(total)
        steps.append(f"Tổng điểm bằng chứng: {total} -> {VERDICT_LABELS[verdict]}")

        return CheckResult(clean_text, verdict, total, text_probability, links, evidence, steps)

    def url_probability(self, url: str) -> float:
        """Xác suất lừa đảo của một link theo model link."""
        features = extract_many([strip_scheme_and_www(url)])[MODEL_FEATURES]
        return float(self.url_model.predict_proba(features)[0, 1])
