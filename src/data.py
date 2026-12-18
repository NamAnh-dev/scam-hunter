"""Đọc bộ dữ liệu PhishVN và chuẩn bị bảng để train.

Tải dữ liệu (làm một lần, bằng tay trên trình duyệt):
    1. Vào https://data.mendeley.com/datasets/b97hxbxtpd/5
    2. Tải file PhishVN_v3.1.1_open.zip (6,39 MB)
    3. Giải nén, đặt file dataset_url.csv vào data/raw/phishvn/

Ba điều tác giả bộ dữ liệu dặn (xem mô tả trên Mendeley), và code này làm theo:
    1. Dùng cột `split` có sẵn (train/val/test). Họ chia theo thời gian và theo
       tên miền, nên một chiến dịch lừa đảo không nằm ở cả train lẫn test.
    2. Có nhiều dòng trùng URL -> giữ 1 dòng mỗi URL trong mỗi phần.
    3. Việc link có "https" hay không là do cách thu thập, không phải tín hiệu thật
       -> bỏ phần "http(s)://" và "www." trước khi tính đặc trưng.
"""

from pathlib import Path

import pandas as pd

from src.url_features import FEATURE_NAMES, extract_many

DEFAULT_PATH = Path("data/raw/phishvn/dataset_url.csv")

# Các cột bắt buộc phải có trong file (theo docs/schema.md của PhishVN)
REQUIRED_COLUMNS = ["url", "label", "split"]

# Đặc trưng KHÔNG dùng để train:
#   has_https: tác giả ghi rõ là "collection artefact" (do cách thu thập dữ liệu)
EXCLUDED_FEATURES = ["has_https"]
MODEL_FEATURES = [name for name in FEATURE_NAMES if name not in EXCLUDED_FEATURES]


def strip_scheme_and_www(url: str) -> str:
    """Bỏ "http://", "https://" và "www." ở đầu link, viết thường.

    Ví dụ: "HTTPS://www.Momo.vn/abc" -> "momo.vn/abc"
    """
    url = url.strip().lower()
    for prefix in ("https://", "http://"):
        if url.startswith(prefix):
            url = url[len(prefix):]
    if url.startswith("www."):
        url = url[len("www."):]
    return url


def load_phishvn(path: Path = DEFAULT_PATH) -> pd.DataFrame:
    """Đọc dataset_url.csv, làm sạch, trả về bảng gọn để dùng.

    Cột trả về:
        url_clean    : link đã bỏ http(s):// và www.
        is_phishing  : 1 = lừa đảo, 0 = bình thường
        split        : train / val / test
        tier, scenario, source : giữ lại để phân tích lỗi (nếu file có)
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Không thấy {path}. Xem hướng dẫn tải dữ liệu ở đầu file src/data.py."
        )

    df = pd.read_csv(path, dtype=str)

    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"File thiếu cột: {missing}")

    df = df.dropna(subset=["url", "label", "split"])
    df["url_clean"] = df["url"].map(strip_scheme_and_www)
    df["is_phishing"] = (df["label"].str.lower() == "phishing").astype(int)

    # Cột phụ để phân tích lỗi; nếu file không có thì điền "unknown"
    for col in ["tier", "scenario", "source"]:
        df[col] = df[col].fillna("unknown") if col in df.columns else "unknown"

    # Giữ 1 dòng cho mỗi URL trong mỗi phần train/val/test
    before = len(df)
    df = df.drop_duplicates(subset=["split", "url_clean"]).reset_index(drop=True)
    print(f"Đã đọc {before:,} dòng, bỏ {before - len(df):,} dòng trùng URL, còn {len(df):,} dòng.")

    keep = ["url_clean", "is_phishing", "split", "tier", "scenario", "source"]
    return df[keep]


def make_xy(df: pd.DataFrame, split: str) -> tuple[pd.DataFrame, pd.Series]:
    """Lấy bảng đặc trưng X và nhãn y cho một phần (train / val / test)."""
    part = df[df["split"] == split]
    X = extract_many(part["url_clean"].tolist())[MODEL_FEATURES]
    y = part["is_phishing"].reset_index(drop=True)
    return X, y
