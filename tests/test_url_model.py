"""Test cho src/url_model.py và src/train_url.py."""

import numpy as np
import pandas as pd
import pytest

from src.data import load_phishvn, make_xy
from src.train_url import compare, domain_group, recall_by_group, score_all_models
from src.url_features import extract_many
from src.url_model import (
    evaluate,
    group_balanced_weights,
    pick_threshold,
    rule_score,
    within_group_pr_auc,
)


def test_rule_score_ranks_fake_link_higher():
    X = extract_many(["momo.vn", "vietcombank-xacminh.xyz/dang-nhap"])
    scores = rule_score(X)
    assert scores[1] > scores[0]
    assert scores[0] == 0


def test_pick_threshold_separates_perfect_scores():
    y = np.array([0, 0, 1, 1])
    scores = np.array([0.1, 0.2, 0.8, 0.9])
    threshold = pick_threshold(y, scores)
    # Ngưỡng nằm giữa 0.2 và 0.8 thì F1 = 1
    assert 0.2 < threshold <= 0.8


def test_evaluate_perfect_prediction():
    y = np.array([0, 1, 0, 1])
    scores = np.array([0.1, 0.9, 0.2, 0.7])
    m = evaluate(y, scores, threshold=0.5)
    assert m["precision"] == m["recall"] == m["f1"] == 1.0
    assert m["pr_auc"] == 1.0


def test_whole_pipeline_runs_on_fake_data(fake_phishvn_csv):
    df = load_phishvn(fake_phishvn_csv)
    df["domain_group"] = df["url_clean"].map(domain_group)
    X_train, y_train = make_xy(df, "train")
    X_val, _ = make_xy(df, "val")
    X_test, _ = make_xy(df, "test")
    parts = {s: df[df["split"] == s].reset_index(drop=True) for s in ["train", "val", "test"]}

    results = score_all_models(X_train, y_train, parts["train"]["domain_group"], X_val, X_test)
    table = compare(results, parts["val"], parts["test"])

    assert set(table["model"]) == {"rule", "logistic_regression", "gradient_boosting",
                                   "gradient_boosting_group_balanced", "random (tham chiếu)"}
    assert table["test_pr_auc"].between(0, 1).all()


@pytest.mark.parametrize("url, expected", [
    ("abc.gov.vn", "gov/edu .vn"),
    ("truong.edu.vn/tin-tuc", "gov/edu .vn"),
    ("vpbank-uudai.com.vn", ".vn khác"),
    ("33win.com", "không phải .vn"),
])
def test_domain_group(url, expected):
    assert domain_group(url) == expected


def test_group_balanced_weights_make_each_cell_equal():
    groups = ["vn", "vn", "vn", "vn", "foreign", "foreign"]
    labels = [0, 0, 0, 1, 1, 1]
    w = group_balanced_weights(groups, labels)

    # Mỗi ô (nhóm, nhãn) có tổng trọng số bằng nhau
    cells = pd.DataFrame({"g": groups, "y": labels, "w": w}).groupby(["g", "y"])["w"].sum()
    assert np.allclose(cells, cells.iloc[0])
    # Ô nhỏ (vn, 1) có 1 link -> trọng số mỗi link lớn gấp 3 lần ô (vn, 0) có 3 link
    assert w[3] == pytest.approx(3 * w[0])


def test_within_group_pr_auc_ignores_group_shortcut():
    # Điểm số chỉ phản ánh nhóm (nhóm A điểm cao, nhóm B điểm thấp), bên trong nhóm thì xếp ngược.
    # PR-AUC tổng có thể ổn, nhưng PR-AUC trong từng nhóm phải thấp.
    y = np.array([1, 1, 0, 0, 1, 0])
    scores = np.array([0.8, 0.7, 0.9, 0.85, 0.1, 0.2])
    groups = np.array(["A", "A", "A", "A", "B", "B"])
    assert within_group_pr_auc(y, scores, groups) < 0.6


def test_recall_by_group():
    test_df = pd.DataFrame({
        "is_phishing": [1, 1, 1, 0],
        "scenario": ["bank", "bank", "gov", "other"],
    })
    y_pred = np.array([True, False, True, False])
    table = recall_by_group(test_df, y_pred, "scenario")

    assert table.loc["bank", "recall"] == 0.5
    assert table.loc["gov", "recall"] == 1.0
    assert "other" not in table.index   # link bình thường không tính vào recall
