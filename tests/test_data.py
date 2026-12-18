"""Test cho src/data.py (dùng dữ liệu giả trong conftest.py)."""

import pandas as pd
import pytest

from src.data import MODEL_FEATURES, load_phishvn, make_xy, strip_scheme_and_www


@pytest.mark.parametrize("url, expected", [
    ("https://www.Momo.vn/abc", "momo.vn/abc"),
    ("http://vcb-otp.xyz", "vcb-otp.xyz"),
    ("abc.com", "abc.com"),
])
def test_strip_scheme_and_www(url, expected):
    assert strip_scheme_and_www(url) == expected


def test_load_maps_labels_and_drops_duplicates(fake_phishvn_csv):
    df = load_phishvn(fake_phishvn_csv)

    # 3 phần x (6 benign + 7 phishing) = 39 dòng; dòng trùng thêm vào đã bị bỏ
    assert len(df) == 39
    assert set(df["is_phishing"]) == {0, 1}
    assert df["url_clean"].str.startswith(("http", "www.")).sum() == 0
    assert (df["tier"] == "unknown").sum() == 18   # tier trống -> "unknown"


def test_load_missing_file_gives_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="src/data.py"):
        load_phishvn(tmp_path / "khong_co.csv")


def test_load_missing_column_gives_clear_error(tmp_path):
    path = tmp_path / "bad.csv"
    pd.DataFrame({"url": ["a.com"], "label": ["benign"]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="split"):
        load_phishvn(path)


def test_make_xy_excludes_https_feature(fake_phishvn_csv):
    df = load_phishvn(fake_phishvn_csv)
    X, y = make_xy(df, "train")

    assert "has_https" not in X.columns
    assert list(X.columns) == MODEL_FEATURES
    assert len(X) == len(y) == 13
