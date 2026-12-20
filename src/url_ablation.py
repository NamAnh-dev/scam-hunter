"""Ablation cho model link: bỏ từng nhóm đặc trưng rồi đo lại, để thấy model dựa vào đâu.

Câu hỏi: PR-AUC 0.92 của model link có phải chủ yếu nhờ "đuôi .vn = an toàn" không?
Cách trả lời: train lại cùng model, cùng dữ liệu, chỉ bỏ một nhóm đặc trưng:

    tất cả đặc trưng           mốc so sánh
    bỏ đặc trưng đuôi tên miền is_vn_domain, has_suspicious_tld
    bỏ đặc trưng thương hiệu   brand_in_host, brand_not_official

Nếu bỏ đuôi tên miền mà PR-AUC tổng giảm mạnh còn PR-AUC trong nhóm .vn không giảm (hoặc tăng),
nghĩa là phần lớn điểm tổng đến từ việc đoán theo nhóm chứ không phải từ dấu hiệu lừa đảo thật.

Ngưỡng để tính "bắt được bao nhiêu link lừa đảo .vn" chọn trên validation, không nhìn test.
Chạy:  python -m src.url_ablation   (khoảng 1–2 phút, cần dữ liệu PhishVN trong data/raw/)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from src.data import MODEL_FEATURES, load_phishvn, make_xy
from src.train_url import FOREIGN, domain_group
from src.url_model import build_models, pick_threshold

REPORT_PATH = Path("reports/url_ablation.md")

FEATURE_SETS = {
    "tất cả đặc trưng": [],
    "bỏ đặc trưng đuôi tên miền": ["is_vn_domain", "has_suspicious_tld"],
    "bỏ đặc trưng thương hiệu": ["brand_in_host", "brand_not_official"],
}


def drop_features(columns: list[str], removed: list[str]) -> list[str]:
    """Danh sách cột còn lại sau khi bỏ một nhóm (giữ nguyên thứ tự). Báo lỗi nếu tên cột sai."""
    unknown = set(removed) - set(columns)
    if unknown:
        raise ValueError(f"Không có các cột: {sorted(unknown)}")
    return [c for c in columns if c not in removed]


def score_feature_set(model, X_train, y_train, X_val, y_val, X_test, y_test, test_is_vn) -> dict:
    """Train một model trên các cột đã cho, trả về các chỉ số trên test."""
    model.fit(X_train, y_train)
    val_scores = model.predict_proba(X_val)[:, 1]
    test_scores = model.predict_proba(X_test)[:, 1]
    threshold = pick_threshold(y_val, val_scores)

    y_test = np.asarray(y_test)
    vn_phishing = test_is_vn & (y_test == 1)
    foreign_benign = ~test_is_vn & (y_test == 0)
    return {
        "PR-AUC tổng": average_precision_score(y_test, test_scores),
        "PR-AUC trong nhóm .vn": average_precision_score(y_test[test_is_vn], test_scores[test_is_vn]),
        "PR-AUC nhóm khác": average_precision_score(y_test[~test_is_vn], test_scores[~test_is_vn]),
        "Bắt được lừa đảo .vn": float((test_scores[vn_phishing] >= threshold).mean()),
        "Báo nhầm web nước ngoài": float((test_scores[foreign_benign] >= threshold).mean()),
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    df = load_phishvn()
    X_train, y_train = make_xy(df, "train")
    X_val, y_val = make_xy(df, "val")
    X_test, y_test = make_xy(df, "test")
    test_is_vn = (df.loc[df["split"] == "test", "url_clean"].map(domain_group) != FOREIGN).to_numpy()

    rows = []
    for model_name in ["logistic_regression", "gradient_boosting"]:
        for set_name, removed in FEATURE_SETS.items():
            columns = drop_features(MODEL_FEATURES, removed)
            print(f"{model_name}: {set_name} ({len(columns)} cột)")
            model = build_models()[model_name]
            result = score_feature_set(
                model, X_train[columns], y_train, X_val[columns], y_val, X_test[columns], y_test, test_is_vn
            )
            rows.append({"Model": model_name, "Đặc trưng": set_name, **result})

    table = pd.DataFrame(rows)
    shown = table.copy()
    for col in ["PR-AUC tổng", "PR-AUC trong nhóm .vn", "PR-AUC nhóm khác"]:
        shown[col] = shown[col].map("{:.3f}".format)
    for col in ["Bắt được lừa đảo .vn", "Báo nhầm web nước ngoài"]:
        shown[col] = shown[col].map("{:.0%}".format)

    report = "\n".join([
        "# Ablation model link (sinh tự động bởi `python -m src.url_ablation`)",
        "",
        "Cùng dữ liệu PhishVN, cùng cách chia train / val / test, chỉ bỏ một nhóm đặc trưng.",
        "Ngưỡng chọn trên validation (F1 cao nhất), các cột còn lại tính trên test.",
        "",
        shown.to_markdown(index=False),
        "",
    ])
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
