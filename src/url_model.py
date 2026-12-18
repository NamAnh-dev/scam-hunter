"""Các model phân loại link và cách đánh giá.

Ba cách được so sánh, từ đơn giản đến phức tạp:
    1. Luật (rule): đếm số "dấu hiệu đỏ". Không cần học gì cả.
    2. Logistic Regression: model tuyến tính, dễ giải thích bằng hệ số.
    3. Gradient Boosting (HistGradientBoosting của scikit-learn):
       nhiều cây quyết định nhỏ ghép lại, giống LightGBM nhưng không cần cài thêm.

Nguyên tắc: model phức tạp chỉ đáng dùng nếu nó THẮNG RÕ cách đơn giản.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42

# Các "dấu hiệu đỏ" dùng cho luật. Mỗi dấu hiệu có = +1 điểm.
RED_FLAGS = [
    "brand_not_official",
    "has_suspicious_tld",
    "has_ip_host",
    "has_at_symbol",
    "is_shortener",
    "has_punycode",
]


def rule_score(X: pd.DataFrame) -> np.ndarray:
    """Điểm luật = số dấu hiệu đỏ + 1 nếu có từ khoá đáng ngờ. Điểm càng cao càng đáng ngờ."""
    score = X[RED_FLAGS].sum(axis=1) + (X["num_suspicious_words"] > 0).astype(int)
    return score.to_numpy(dtype=float)


def build_models() -> dict:
    """Tạo các model cần học. Trả về dict: tên -> model chưa train."""
    return {
        "logistic_regression": make_pipeline(
            # Chuẩn hoá để các đặc trưng có cùng thang đo (độ dài ~100 vs cờ 0/1)
            StandardScaler(),
            LogisticRegression(max_iter=1000, class_weight="balanced"),
        ),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_iter=200,
            learning_rate=0.1,
            class_weight="balanced",
            random_state=SEED,
        ),
    }


def group_balanced_weights(groups, labels) -> np.ndarray:
    """Trọng số để MỖI Ô (nhóm, nhãn) có tổng trọng số bằng nhau.

    Vì sao cần? Trong PhishVN, link bình thường phần lớn có đuôi .vn, còn link lừa đảo phần lớn
    thì không. Model sẽ học "đuôi .vn = an toàn" thay vì học dấu hiệu lừa đảo thật.
    Cân bằng từng ô buộc model phải phân biệt được lừa đảo / bình thường BÊN TRONG mỗi nhóm.

    Ví dụ: ô (".vn", lừa đảo) chỉ có 10 link còn ô (".vn", bình thường) có 1000 link
    -> mỗi link trong ô nhỏ được trọng số lớn gấp 100 lần.
    """
    cells = pd.Series(list(zip(groups, labels, strict=True)))
    cell_size = cells.map(cells.value_counts())
    n_cells = cells.nunique()
    weights = len(cells) / (n_cells * cell_size)
    return weights.to_numpy(dtype=float)


def build_group_balanced_model():
    """Gradient Boosting, train với group_balanced_weights (không dùng class_weight nữa,
    vì trọng số theo ô đã cân bằng sẵn cả hai lớp)."""
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, random_state=SEED)


def pick_threshold(y_true, scores) -> float:
    """Chọn ngưỡng cho F1 cao nhất. CHỈ gọi trên tập validation, không bao giờ trên test.

    precision_recall_curve thử sẵn mọi ngưỡng và trả về precision, recall tương ứng.
    Điểm >= ngưỡng thì đoán là lừa đảo.
    """
    precision, recall, thresholds = precision_recall_curve(y_true, scores)

    # precision và recall dài hơn thresholds 1 phần tử (điểm cuối), nên bỏ phần tử cuối
    precision, recall = precision[:-1], recall[:-1]

    # F1 = 2PR / (P + R); thêm 1e-12 để không chia cho 0
    f1 = 2 * precision * recall / (precision + recall + 1e-12)
    return float(thresholds[np.argmax(f1)])


def within_group_pr_auc(y_true, scores, groups) -> float:
    """Tính PR-AUC riêng trong từng nhóm, rồi lấy trung bình.

    Mỗi nhóm đóng góp ngang nhau, nên model không thể đạt điểm cao chỉ nhờ
    "đoán theo nhóm" (ví dụ đoán theo đuôi .vn). Nhóm chỉ có một lớp thì bỏ qua.
    """
    y_true, scores, groups = np.asarray(y_true), np.asarray(scores), np.asarray(groups)
    values = []
    for group in np.unique(groups):
        mask = groups == group
        if len(np.unique(y_true[mask])) == 2:
            values.append(average_precision_score(y_true[mask], scores[mask]))
    return float(np.mean(values)) if values else float("nan")


def evaluate(y_true, scores, threshold: float) -> dict:
    """Tính các chỉ số đánh giá.

    - pr_auc  : diện tích dưới đường Precision-Recall. Hợp với dữ liệu lệch lớp.
    - roc_auc : khả năng xếp link lừa đảo cao hơn link thường.
    - precision / recall / f1 : tại ngưỡng đã chọn trên validation.
    """
    y_pred = scores >= threshold
    return {
        "pr_auc": average_precision_score(y_true, scores),
        "roc_auc": roc_auc_score(y_true, scores),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "threshold": threshold,
    }
