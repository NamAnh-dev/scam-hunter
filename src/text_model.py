"""Model phân loại tin nhắn lừa đảo.

So sánh từ đơn giản đến phức tạp:
    1. Luật "có link không": đoán lừa đảo nếu tin nhắn chứa đường link.
    2. Luật từ khoá: đếm các từ hay gặp trong tin lừa đảo.
    3. TF-IDF + Logistic Regression: học từ dữ liệu.

Vì sao TF-IDF theo KÝ TỰ (char n-gram) mà không theo từ?
    Tiếng Việt viết tách âm tiết ("chuyển khoản"), lại hay viết tắt / sai chính tả
    ("ck", "chuyen khoan", "k0"). Cắt chuỗi thành các mẩu 2–5 ký tự giúp model
    vẫn nhận ra khi chữ bị viết lệch một chút, mà không cần bộ tách từ tiếng Việt.
"""

import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

LINK_PATTERN = re.compile(r"https?://|www\.|\.(?:com|vn|net|info|xyz|top|online|site|me)\b", re.IGNORECASE)

# Từ khoá hay gặp trong tin nhắn lừa đảo (viết thường)
SCAM_KEYWORDS = [
    "otp", "mật khẩu", "xác minh", "xác thực", "khóa", "khoá", "đăng nhập",
    "chuyển khoản", "nhiệm vụ", "hoa hồng", "trúng thưởng", "nhận thưởng",
    "từ khôi phục", "bấm vào", "nhấn vào", "link", "nạp tiền", "ngay lập tức",
]


def has_link(texts) -> np.ndarray:
    """1 nếu tin nhắn có đường link, 0 nếu không."""
    return np.array([int(bool(LINK_PATTERN.search(t))) for t in texts], dtype=float)


def keyword_score(texts) -> np.ndarray:
    """Số từ khoá lừa đảo xuất hiện trong mỗi tin nhắn."""
    scores = []
    for text in texts:
        lower = text.lower()
        scores.append(sum(keyword in lower for keyword in SCAM_KEYWORDS))
    return np.array(scores, dtype=float)


# Số điện thoại đã bị che bằng chữ x, ví dụ "09xx.xxx.xxx", "1800.xxxx".
# Bản public của VNPhish che số kiểu này, gần như chỉ ở tin lừa đảo -> model học nhầm "có xxx = lừa đảo".
# Phần sau cho phép các nhóm cách nhau bằng dấu cách ("09xx xxx xxx"): mỗi nhóm thêm phải có ít nhất 2 ký tự,
# chỉ gồm số và x, và có ít nhất một chữ x (để không nuốt chữ thường như "xin" hay năm "2024").
MASKED_PHONE = re.compile(
    r"\b\d[\dx.\-]{2,}x(?:[.\-]?[\dx])*(?:\s(?=[\dx]{2,}\b)\d*x[\dx]*\b)*",
    re.IGNORECASE,
)

# Số tiền có dấu phân cách hàng nghìn, ví dụ "5,000,000 VND", "48.500.000đ".
# Tin bình thường trong VNPhish hay viết "5,000,000 VND", tin lừa đảo hay viết "5.000.000đ"
# -> model có thể học cách VIẾT số tiền thay vì nội dung. Đổi hết thành [MONEY].
MONEY = re.compile(r"\d{1,3}(?:[.,]\d{3})+(?!\d)(?:\s*(?:vnđ|vnd|đồng|đ))?", re.IGNORECASE)


def normalize_text(text: str) -> str:
    """Viết thường, đổi số điện thoại đã che thành [PHONE], số tiền thành [MONEY].

    Ví dụ:
        >>> normalize_text("Gọi 09xx.xxx.xxx để nhận 5.000.000đ")
        'gọi [PHONE] để nhận [MONEY]'
    """
    text = text.lower()
    # Bước che thông tin cá nhân (src/pii.py) chạy trước và đã đổi SĐT thật thành "[PHONE]";
    # viết thường xong thì thành "[phone]". Đổi lại chữ hoa để SĐT thật và SĐT đã che ra CÙNG một token
    # (vectorizer dùng hàm này làm bước tiền xử lý nên không tự viết thường thêm lần nữa).
    text = text.replace("[phone]", "[PHONE]")
    text = MASKED_PHONE.sub("[PHONE]", text)
    text = MONEY.sub("[MONEY]", text)
    return text


def build_text_model(normalize: bool = True):
    """TF-IDF theo ký tự + Logistic Regression (4 nhãn).

    normalize=True: chuẩn hoá văn bản bằng normalize_text trước khi cắt mẩu ký tự.
    Đặt bước chuẩn hoá BÊN TRONG model để lúc dùng thật cũng tự chạy, không bị quên.
    """
    return make_pipeline(
        TfidfVectorizer(
            analyzer="char_wb",    # mẩu ký tự, không vượt qua ranh giới giữa các từ
            ngram_range=(2, 5),    # mẩu dài 2 đến 5 ký tự
            min_df=2,              # bỏ mẩu chỉ xuất hiện trong 1 tin nhắn
            sublinear_tf=True,     # lặp 10 lần không quan trọng gấp 10 lần lặp 1 lần
            preprocessor=normalize_text if normalize else str.lower,
        ),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )


def scam_probability(model, texts) -> np.ndarray:
    """Xác suất là lừa đảo = 1 - xác suất là "benign"."""
    proba = model.predict_proba(texts)
    benign_column = list(model.classes_).index("benign")
    return 1 - proba[:, benign_column]


def top_features(model, n: int = 8) -> pd.DataFrame:
    """Các mẩu ký tự có trọng số lớn nhất cho mỗi nhãn: model đang "nhìn" vào đâu?"""
    vectorizer, classifier = model[0], model[-1]   # bước đầu và bước cuối của pipeline
    names = vectorizer.get_feature_names_out()
    rows = {}
    for i, label in enumerate(classifier.classes_):
        best = np.argsort(classifier.coef_[i])[::-1][:n]
        rows[label] = [repr(names[j]) for j in best]
    return pd.DataFrame(rows)
