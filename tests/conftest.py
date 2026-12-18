"""Dữ liệu giả lập nhỏ, có cùng cột với PhishVN, để test mà không cần tải dữ liệu thật.

pytest tự đọc file conftest.py, nên mọi test đều dùng được fixture `fake_phishvn_csv`.
"""

import pandas as pd
import pytest

BENIGN = ["momo.vn", "shopee.vn", "tiki.vn", "vnexpress.net", "google.com", "zing.vn"]
PHISHING = [
    "vietcombank-xacminh.xyz/dang-nhap",
    "vcb-hotro.top/otp",
    "momo-nhanqua.online/login",
    "192.168.1.10/verify",
    "bit.ly/3abcXYZ",
    "shopee-trungthuong.site/nhan-qua",
    "vpbank.hotrokhachhang-uudai.com.vn",   # lừa đảo đuôi .vn
]


def make_fake_rows() -> list[dict]:
    """Mỗi phần train/val/test có đủ 2 lớp, kèm vài dòng trùng để test việc bỏ trùng."""
    rows = []
    for split in ["train", "val", "test"]:
        for i, domain in enumerate(BENIGN):
            rows.append({"url": f"https://{split}{i}.{domain}", "label": "benign",
                         "split": split, "tier": None, "scenario": "other"})
        for i, url in enumerate(PHISHING):
            rows.append({"url": f"http://{split}{i}.{url}", "label": "phishing",
                         "split": split, "tier": "gold", "scenario": "bank"})
    # Dòng trùng: cùng URL, chỉ khác "https://www." -> phải bị bỏ
    rows.append({"url": "https://www.train0.momo.vn", "label": "benign",
                 "split": "train", "tier": None, "scenario": "other"})
    return rows


@pytest.fixture
def fake_phishvn_csv(tmp_path):
    """Ghi dữ liệu giả ra file CSV tạm, trả về đường dẫn file."""
    path = tmp_path / "dataset_url.csv"
    pd.DataFrame(make_fake_rows()).to_csv(path, index=False)
    return path
