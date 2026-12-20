"""Test cho src/url_ablation.py (phần không cần dữ liệu thật)."""

import numpy as np
import pandas as pd
import pytest

from src.data import MODEL_FEATURES
from src.url_ablation import FEATURE_SETS, drop_features, score_feature_set
from src.url_model import build_models


def test_drop_features_keeps_order_and_removes_only_the_group():
    columns = drop_features(MODEL_FEATURES, ["is_vn_domain", "has_suspicious_tld"])
    assert "is_vn_domain" not in columns and "has_suspicious_tld" not in columns
    assert len(columns) == len(MODEL_FEATURES) - 2
    assert columns == [c for c in MODEL_FEATURES if c in columns]


def test_drop_features_rejects_unknown_column():
    with pytest.raises(ValueError, match="Không có các cột"):
        drop_features(MODEL_FEATURES, ["cot_khong_ton_tai"])


def test_every_feature_set_refers_to_real_columns():
    for removed in FEATURE_SETS.values():
        drop_features(MODEL_FEATURES, removed)


def test_score_feature_set_on_a_tiny_fake_dataset():
    rng = np.random.default_rng(0)
    n = 400
    X = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n)})
    y = pd.Series((X["a"] + 0.3 * rng.normal(size=n) > 0).astype(int))
    is_vn = rng.uniform(size=n) < 0.3
    result = score_feature_set(build_models()["logistic_regression"], X, y, X, y, X, y, is_vn)
    assert result["PR-AUC tổng"] > 0.9
    assert 0.0 <= result["Bắt được lừa đảo .vn"] <= 1.0
    assert 0.0 <= result["Báo nhầm web nước ngoài"] <= 1.0
