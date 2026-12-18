"""Đọc dữ liệu tin nhắn: VNPhish (tin nhắn lừa đảo do AI tạo) và ViSpamReviews (bình luận thật).

VNPhish (Hugging Face: wikiepeidia/vnphish-dataset, giấy phép CC BY-NC 4.0)
    2.097 tin nhắn tiếng Việt, 4 nhãn:
        bank_impersonation      giả danh ngân hàng
        task_scam               lừa "làm nhiệm vụ", "việc nhẹ lương cao"
        zalo_social_engineering lừa qua Zalo (xin mã, từ khôi phục ví...)
        benign                  tin nhắn bình thường
    Tin nhắn do AI viết dựa trên các cảnh báo lừa đảo thật, KHÔNG phải tin nhắn thật.
    Tác giả đã chia sẵn train/validation/test theo kịch bản gốc (seed_id), nên các
    câu viết lại từ cùng một kịch bản không nằm ở cả train lẫn test.

ViSpamReviews (Hugging Face: visolex/ViSpamReviews)
    Bình luận mua sắm THẬT. Ta chỉ lấy các bình luận bình thường (không spam)
    để kiểm tra: model học từ tin nhắn do AI viết có báo nhầm trên văn bản thật không?
"""

from pathlib import Path

import pandas as pd

from src.pii import redact_pii

VNPHISH_DIR = Path("data/raw/vnphish")
REVIEWS_PATH = Path("data/raw/visolex_spam/ViSpamReviews.csv")

SPLITS = ["train", "validation", "test"]
LABELS = ["benign", "bank_impersonation", "task_scam", "zalo_social_engineering"]


def load_vnphish(folder: Path = VNPHISH_DIR) -> pd.DataFrame:
    """Đọc 3 file train/validation/test của VNPhish, gộp thành một bảng.

    Cột trả về:
        text        tin nhắn đã che thông tin cá nhân
        label       1 trong 4 nhãn ở LABELS
        is_scam     1 nếu là lừa đảo (mọi nhãn trừ benign), 0 nếu bình thường
        split       train / validation / test
        source      model AI nào đã viết tin nhắn (để kiểm tra "đường tắt")
        judge_pass  tin nhắn có qua vòng chấm chất lượng không (True/False)
    """
    folder = Path(folder)
    if not (folder / "train.jsonl").exists():
        raise FileNotFoundError(f"Không thấy dữ liệu VNPhish trong {folder}.")

    parts = []
    for split in SPLITS:
        part = pd.read_json(folder / f"{split}.jsonl", lines=True)
        part["split"] = split
        part["row_index"] = range(len(part))   # để nối với điểm chấm chất lượng
        parts.append(part)
    df = pd.concat(parts, ignore_index=True)

    # Điểm chấm chất lượng (nếu có file): nối theo (split, row_index)
    judge_path = folder / "judge_scores.jsonl"
    if judge_path.exists():
        judge = pd.read_json(judge_path, lines=True)[["split", "row_index", "judge_pass"]]
        df = df.merge(judge, on=["split", "row_index"], how="left")
    else:
        df["judge_pass"] = True

    # Che thông tin cá nhân trước mọi bước khác, giống như khi chạy thật
    df["text"] = df["text"].map(lambda t: redact_pii(t).text)
    df["is_scam"] = (df["label"] != "benign").astype(int)

    return df[["text", "label", "is_scam", "split", "source", "judge_pass"]]


def load_real_reviews(path: Path = REVIEWS_PATH, split: str = "test",
                      n: int | None = None, seed: int = 42) -> list[str]:
    """Lấy các bình luận mua sắm thật KHÔNG phải spam (Label = 0) của một phần dữ liệu.

    split: "train", "dev" hoặc "test" (tên phần trong file gốc).
    n: nếu có, chỉ lấy ngẫu nhiên n bình luận (cố định seed để lần nào chạy cũng giống nhau).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Không thấy {path}.")

    df = pd.read_csv(path)
    normal = df[(df["type"] == split) & (df["Label"] == 0)]["Comment"].dropna()
    if n is not None:
        normal = normal.sample(n=min(n, len(normal)), random_state=seed)
    return [redact_pii(text).text for text in normal]
