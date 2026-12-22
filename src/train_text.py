"""Train và đánh giá model phân loại tin nhắn trên VNPhish.

Chạy (từ thư mục scam-hunter):
    python -m src.train_text

Kết quả:
    reports/text_baseline.md     so sánh, phân tích lỗi, kiểm tra trên văn bản thật
    models/text_model.joblib     model cuối cùng

Bốn phiên bản được so sánh (mỗi bản sửa một vấn đề của bản trước):
    v1_raw               TF-IDF + LR trên VNPhish, không xử lý gì thêm
    v2_normalized        đổi số điện thoại đã che ("09xx.xxx.xxx") thành [PHONE],
                         số tiền thành [MONEY], để model không học cách VIẾT số
    v3_plus_real_benign  v2 + thêm 2.000 bình luận mua sắm THẬT làm ví dụ "bình thường",
                         vì nhãn benign của VNPhish chỉ toàn thông báo ngân hàng
    v4_plus_no_accents   v3 + bản BỎ DẤU của mọi ví dụ train (cả lừa đảo lẫn bình thường, cùng nhãn),
                         vì SMS thật hay viết không dấu mà dữ liệu train gần như toàn tin có dấu

Mỗi bản được chấm trên 3 thứ:
    - test của VNPhish (tin nhắn do AI viết)
    - cùng tập test đó nhưng bỏ hết dấu (cột no_accents_...), vẫn dùng ngưỡng chọn trên validation CÓ dấu
    - bình luận mua sắm thật trong phần TEST của ViSpamReviews (không trùng phần đã train)
      -> bao nhiêu % bị báo nhầm là lừa đảo? Càng thấp càng tốt.
"""

import sys
from functools import partial
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix, f1_score

from src.investigator import remove_accents
from src.messages import LABELS, load_real_reviews, load_vnphish
from src.text_model import build_text_model, has_link, keyword_score, scam_probability, top_features
from src.url_model import evaluate, pick_threshold

REPORT_PATH = Path("reports/text_baseline.md")
MODEL_PATH = Path("models/text_model.joblib")
N_EXTRA_BENIGN = 2000


def score_row(name, score, val, test, test_plain, test_reviews) -> dict:
    """Chọn ngưỡng trên validation, rồi đo trên test và trên bình luận thật."""
    threshold = pick_threshold(val["is_scam"], score(val["text"]))
    m = evaluate(test["is_scam"], score(test["text"]), threshold)
    plain = evaluate(test["is_scam"], score(test_plain), threshold)
    return {
        "model": name,
        "test_pr_auc": m["pr_auc"],
        "test_precision": m["precision"],
        "test_recall": m["recall"],
        "test_f1": m["f1"],
        "no_accents_precision": plain["precision"],
        "no_accents_recall": plain["recall"],
        "real_review_false_alarm": float(np.mean(score(test_reviews) >= threshold)),
        "threshold": threshold,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    df = load_vnphish()
    train = df[df["split"] == "train"]
    val = df[df["split"] == "validation"]
    test = df[df["split"] == "test"]
    test_reviews = load_real_reviews(split="test")
    extra_benign = load_real_reviews(split="train", n=N_EXTRA_BENIGN)
    print(f"VNPhish: train {len(train)}, validation {len(val)}, test {len(test)}")
    print(f"Bình luận thật: {len(extra_benign)} thêm vào train, {len(test_reviews)} để kiểm tra")

    test_plain = test["text"].map(remove_accents)
    rows = []

    # --- Luật đơn giản (không cần học) ---------------------------------------
    for name, rule in [("rule_has_link", has_link), ("rule_keywords", keyword_score)]:
        rows.append(score_row(name, rule, val, test, test_plain, test_reviews))

    # --- Bốn phiên bản model ----------------------------------------------------
    train_v3_text = pd.concat([train["text"], pd.Series(extra_benign)], ignore_index=True)
    train_v3_label = pd.concat([train["label"], pd.Series(["benign"] * len(extra_benign))],
                               ignore_index=True)
    # Thêm bản không dấu của CẢ hai lớp: nếu chỉ thêm cho tin lừa đảo, model sẽ học "không dấu = lừa đảo"
    train_v4_text = pd.concat([train_v3_text, train_v3_text.map(remove_accents)], ignore_index=True)
    train_v4_label = pd.concat([train_v3_label, train_v3_label], ignore_index=True)
    versions = {
        "v1_raw": (build_text_model(normalize=False), train["text"], train["label"]),
        "v2_normalized": (build_text_model(normalize=True), train["text"], train["label"]),
        "v3_plus_real_benign": (build_text_model(normalize=True), train_v3_text, train_v3_label),
        "v4_plus_no_accents": (build_text_model(normalize=True), train_v4_text, train_v4_label),
    }
    models = {}
    for name, (model, texts, labels) in versions.items():
        print(f"Đang train {name}...")
        model.fit(texts, labels)
        models[name] = model
        rows.append(score_row(name, partial(scam_probability, model), val, test, test_plain, test_reviews))

    table = pd.DataFrame(rows).round(3)
    print(table.to_string(index=False))

    # --- Phân tích chi tiết cho phiên bản cuối --------------------------------
    final_name = "v4_plus_no_accents"
    model = models[final_name]
    threshold = float(table.loc[table["model"] == final_name, "threshold"].iloc[0])
    details = analyse(model, threshold, test, test_reviews)

    write_report(table, final_name, threshold, details, top_features(models["v1_raw"]),
                 top_features(model))

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"model": model, "threshold": threshold}, MODEL_PATH)
    print(f"Đã lưu model {final_name} vào {MODEL_PATH}")


def analyse(model, threshold, test, test_reviews) -> dict:
    """Phân loại 4 nhãn, kiểm tra đường tắt theo nguồn sinh, lỗi sai, bình luận bị báo nhầm."""
    test_pred = model.predict(test["text"])
    test = test.assign(scam_prob=scam_probability(model, test["text"]))
    test = test.assign(predicted_scam=(test["scam_prob"] >= threshold).astype(int))

    review_probs = scam_probability(model, test_reviews)
    flagged = [text for text, p in zip(test_reviews, review_probs, strict=True) if p >= threshold]

    return {
        "macro_f1": f1_score(test["label"], test_pred, average="macro"),
        "report": classification_report(test["label"], test_pred, labels=LABELS, digits=3),
        "confusion": pd.DataFrame(confusion_matrix(test["label"], test_pred, labels=LABELS),
                                  index=LABELS, columns=LABELS),
        "by_source": (test.assign(correct=test["predicted_scam"] == test["is_scam"])
                      .groupby(["source", "label"])["correct"]
                      .agg(n="size", accuracy="mean").round(3)),
        "wrong": test[test["predicted_scam"] != test["is_scam"]],
        "flagged_reviews": flagged[:10],
    }


def write_report(table, final_name, threshold, d, features_v1, features_final):
    lines = [
        "# Kết quả baseline – phân loại tin nhắn (VNPhish)",
        "",
        "File này do `python -m src.train_text` tự sinh ra. Đừng sửa tay.",
        "",
        "> VNPhish là tin nhắn do AI viết, không phải tin nhắn thật. `real_review_false_alarm` là",
        "> tỉ lệ bình luận mua sắm THẬT, bình thường, bị báo nhầm là lừa đảo (càng thấp càng tốt).",
        "",
        "## 1. So sánh (ngưỡng chọn trên validation)",
        "",
        table.to_markdown(index=False),
        "",
        f"## 2. Phân loại 4 nhãn – {final_name} (test VNPhish)",
        "",
        f"Macro F1: **{d['macro_f1']:.3f}**",
        "",
        "```",
        d["report"],
        "```",
        "",
        "Bảng nhầm lẫn (dòng = nhãn thật, cột = model đoán):",
        "",
        d["confusion"].to_markdown(),
        "",
        "## 3. Kiểm tra đường tắt: độ chính xác theo AI đã viết tin nhắn",
        "",
        d["by_source"].to_markdown(),
        "",
        f"## 4. Bình luận thật bị báo nhầm ({final_name}, ngưỡng {threshold:.3f})",
        "",
        *[f"- {text[:150]}".replace("\n", " ") for text in d["flagged_reviews"]],
        "",
        "## 5. Tin nhắn test bị đoán sai",
        "",
        *[f"- [{row.label}, xác suất lừa đảo {row.scam_prob:.2f}] {row.text[:200]}".replace("\n", " ")
          for row in d["wrong"].itertuples()],
        "",
        "## 6. Model đang nhìn vào đâu? Mẩu ký tự có trọng số lớn nhất",
        "",
        "v1_raw (trước khi sửa):",
        "",
        features_v1.to_markdown(index=False),
        "",
        f"{final_name} (sau khi sửa):",
        "",
        features_final.to_markdown(index=False),
        "",
    ]
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Đã ghi báo cáo vào {REPORT_PATH}")


if __name__ == "__main__":
    main()
