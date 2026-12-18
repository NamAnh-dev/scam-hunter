"""Train và so sánh các model phân loại link trên PhishVN.

Chạy (từ thư mục scam-hunter):
    python -m src.train_url

Kết quả:
    reports/url_baseline.md      bảng so sánh + phân tích lỗi
    models/url_model.joblib      model được chọn

Quy trình chuẩn, để kết quả trên test là trung thực:
    train      -> học model
    validation -> chọn ngưỡng, chọn model, và xem ví dụ lỗi để sửa đặc trưng
    test       -> chỉ dùng để báo cáo

Điều đã học được khi chạy lần đầu: PR-AUC tổng thể rất cao, nhưng model chủ yếu đoán theo
đuôi tên miền (.vn = an toàn). Vì vậy bảng so sánh có thêm các cột đo THEO NHÓM đuôi tên miền,
và model được chọn theo PR-AUC trong từng nhóm (group_pr_auc), không theo PR-AUC tổng.
"""

from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import average_precision_score

from src.data import load_phishvn, make_xy
from src.url_model import (
    build_group_balanced_model,
    build_models,
    evaluate,
    group_balanced_weights,
    pick_threshold,
    rule_score,
    within_group_pr_auc,
)

REPORT_PATH = Path("reports/url_baseline.md")
MODEL_PATH = Path("models/url_model.joblib")
FOREIGN = "không phải .vn"


def domain_group(url_clean: str) -> str:
    """Xếp tên miền vào 3 nhóm, để xem model có dựa quá nhiều vào đuôi .vn không."""
    host = url_clean.split("/")[0]
    if host.endswith((".gov.vn", ".edu.vn")):
        return "gov/edu .vn"
    if host.endswith(".vn"):
        return ".vn khác"
    return FOREIGN


def score_all_models(X_train, y_train, train_groups, X_val, X_test) -> dict:
    """Train từng model, trả về dict: tên -> (điểm trên val, điểm trên test, model)."""
    results = {"rule": (rule_score(X_val), rule_score(X_test), None)}

    for name, model in build_models().items():
        print(f"Đang train {name}...")
        model.fit(X_train, y_train)
        results[name] = (model.predict_proba(X_val)[:, 1], model.predict_proba(X_test)[:, 1], model)

    print("Đang train gradient_boosting_group_balanced...")
    model = build_group_balanced_model()
    model.fit(X_train, y_train, sample_weight=group_balanced_weights(train_groups, y_train))
    results["gradient_boosting_group_balanced"] = (
        model.predict_proba(X_val)[:, 1], model.predict_proba(X_test)[:, 1], model)

    return results


def compare(results: dict, val_df, test_df) -> pd.DataFrame:
    """Chọn ngưỡng trên val, rồi đo tổng thể và theo nhóm đuôi tên miền."""
    y_val, y_test = val_df["is_phishing"], test_df["is_phishing"]
    val_is_vn = val_df["domain_group"] != FOREIGN
    test_is_vn = test_df["domain_group"] != FOREIGN

    rows = []
    for name, (val_scores, test_scores, _) in results.items():
        threshold = pick_threshold(y_val, val_scores)
        m = evaluate(y_test, test_scores, threshold)
        test_pred = test_scores >= threshold
        rows.append({
            "model": name,
            "val_group_pr_auc": within_group_pr_auc(y_val, val_scores, val_is_vn),
            "test_pr_auc": m["pr_auc"],
            # PR-AUC riêng từng nhóm. So với "random" (= tỉ lệ lừa đảo trong nhóm) ở dòng cuối bảng
            "test_pr_auc_vn": average_precision_score(y_test[test_is_vn], test_scores[test_is_vn]),
            "test_pr_auc_foreign": average_precision_score(y_test[~test_is_vn], test_scores[~test_is_vn]),
            "test_f1": m["f1"],
            # Hai điểm yếu đã phát hiện: lừa đảo đuôi .vn, và web nước ngoài bình thường
            "recall_vn_phishing": test_pred[(y_test == 1) & test_is_vn].mean(),
            "false_alarm_foreign_benign": test_pred[(y_test == 0) & ~test_is_vn].mean(),
            "threshold": threshold,
        })

    # Dòng tham chiếu: model đoán ngẫu nhiên có PR-AUC bằng đúng tỉ lệ lừa đảo
    rows.append({
        "model": "random (tham chiếu)",
        "test_pr_auc": y_test.mean(),
        "test_pr_auc_vn": y_test[test_is_vn].mean(),
        "test_pr_auc_foreign": y_test[~test_is_vn].mean(),
    })
    return pd.DataFrame(rows).round(3)


def recall_by_group(test_df, y_pred, column: str) -> pd.DataFrame:
    """Recall theo từng nhóm (ví dụ theo scenario): model bỏ sót nhóm nào nhiều nhất?"""
    phishing = test_df[test_df["is_phishing"] == 1].copy()
    phishing["caught"] = y_pred[test_df["is_phishing"].to_numpy() == 1]
    table = phishing.groupby(column)["caught"].agg(n="size", recall="mean")
    return table.sort_values("n", ascending=False).round(3)


def false_alarm_by_group(test_df, y_pred, column: str) -> pd.DataFrame:
    """Tỉ lệ link BÌNH THƯỜNG bị báo nhầm, theo từng nhóm (ví dụ theo nguồn dữ liệu)."""
    benign = test_df[test_df["is_phishing"] == 0].copy()
    benign["flagged"] = y_pred[test_df["is_phishing"].to_numpy() == 0]
    table = benign.groupby(column)["flagged"].agg(n="size", false_alarm_rate="mean")
    return table.sort_values("n", ascending=False).round(3)


def main():
    df = load_phishvn()
    df["domain_group"] = df["url_clean"].map(domain_group)
    X_train, y_train = make_xy(df, "train")
    X_val, _ = make_xy(df, "val")
    X_test, _ = make_xy(df, "test")
    train_df = df[df["split"] == "train"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    for name, part in [("train", train_df), ("val", val_df), ("test", test_df)]:
        print(f"{name:5s}: {len(part):6,} link, {part['is_phishing'].mean():.1%} lừa đảo")
    composition = pd.crosstab(df["domain_group"], df["is_phishing"].map({0: "bình thường", 1: "lừa đảo"}))

    results = score_all_models(X_train, y_train, train_df["domain_group"], X_val, X_test)
    table = compare(results, val_df, test_df)
    print(table.to_string(index=False))

    # Chọn model theo PR-AUC TRONG TỪNG NHÓM trên VALIDATION (không nhìn test để chọn)
    best_row = table.loc[table["val_group_pr_auc"].idxmax()]
    best_name, best_threshold = best_row["model"], float(best_row["threshold"])
    best_val_scores, best_test_scores, best_model = results[best_name]
    val_pred = best_val_scores >= best_threshold
    test_pred = best_test_scores >= best_threshold

    sections = {
        "Recall theo kịch bản giả mạo (test)": recall_by_group(test_df, test_pred, "scenario"),
        "Recall theo độ tin cậy nhãn (test)": recall_by_group(test_df, test_pred, "tier"),
        "Recall theo đuôi tên miền (test)": recall_by_group(test_df, test_pred, "domain_group"),
        "Báo nhầm theo nguồn link bình thường (test)": false_alarm_by_group(test_df, test_pred, "source"),
        "Báo nhầm theo đuôi tên miền (test)": false_alarm_by_group(test_df, test_pred, "domain_group"),
    }
    # Ví dụ lỗi để phân tích: lấy từ VALIDATION, để việc sửa đặc trưng không "nhìn trộm" test
    missed = val_df[(val_df["is_phishing"] == 1) & ~val_pred]["url_clean"].head(20)
    false_alarms = val_df[(val_df["is_phishing"] == 0) & val_pred]["url_clean"].head(20)

    write_report(composition, table, best_name, sections, missed, false_alarms)

    if best_model is not None:
        MODEL_PATH.parent.mkdir(exist_ok=True)
        joblib.dump({"model": best_model, "threshold": best_threshold}, MODEL_PATH)
        print(f"Đã lưu model {best_name} vào {MODEL_PATH}")
    else:
        print("Luật đơn giản thắng, không có model nào cần lưu.")


def write_report(composition, table, best_name, sections, missed, false_alarms):
    """Ghi kết quả ra file Markdown để đọc lại và đưa vào README."""
    section_lines = []
    for title, section_table in sections.items():
        section_lines += [f"## {title}", "", section_table.to_markdown(), ""]

    lines = [
        "# Kết quả – phân loại link (PhishVN)",
        "",
        "File này do `python -m src.train_url` tự sinh ra. Đừng sửa tay.",
        "",
        "## Thành phần dữ liệu theo đuôi tên miền (sau khi bỏ trùng)",
        "",
        composition.to_markdown(),
        "",
        "## So sánh model (ngưỡng chọn trên val)",
        "",
        "- `val_group_pr_auc`: PR-AUC tính riêng trong nhóm .vn và nhóm không phải .vn, rồi lấy trung bình"
        " (dùng để chọn model).",
        "- `test_pr_auc_vn`, `test_pr_auc_foreign`: PR-AUC trong từng nhóm. So với dòng `random`.",
        "- `recall_vn_phishing`: tỉ lệ link lừa đảo đuôi .vn bị bắt.",
        "- `false_alarm_foreign_benign`: tỉ lệ web nước ngoài bình thường bị báo nhầm.",
        "",
        table.to_markdown(index=False),
        "",
        f"Model được chọn (theo `val_group_pr_auc`): **{best_name}**. Các bảng dưới dùng model này.",
        "",
        *section_lines,
        "## 20 link lừa đảo bị bỏ sót (validation, để phân tích lỗi)",
        "",
        *[f"- `{url}`" for url in missed],
        "",
        "## 20 link bình thường bị báo nhầm (validation)",
        "",
        *[f"- `{url}`" for url in false_alarms],
        "",
    ]
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Đã ghi báo cáo vào {REPORT_PATH}")


if __name__ == "__main__":
    main()
