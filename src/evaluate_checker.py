"""Đo bộ kiểm tra gộp (2 model + công cụ điều tra) trên dữ liệu test.

Chạy (từ thư mục scam-hunter):
    python -m src.evaluate_checker

Đo trên 2 thứ:
    1. Test của VNPhish (220 tin nhắn do AI viết, đã có nhãn)
    2. Bình luận mua sắm thật, bình thường (phần test của ViSpamReviews)

Với bộ kiểm tra, có 3 kết quả chứ không phải 2: lừa đảo / chưa chắc / an toàn.
"Chưa chắc" không tính là sai, nhưng tốn công người duyệt, nên cũng phải đo.
"""

import sys
from pathlib import Path

import pandas as pd

from src.checker import ScamChecker
from src.investigator import remove_accents
from src.messages import load_real_reviews, load_vnphish

REPORT_PATH = Path("reports/checker_eval.md")
VERDICT_ORDER = ["lua_dao", "chua_chac", "an_toan"]


def verdict_table(verdicts: pd.Series, groups: pd.Series) -> pd.DataFrame:
    """Tỉ lệ mỗi kết luận theo từng nhóm (mỗi dòng cộng lại = 100%)."""
    table = pd.crosstab(groups, verdicts, normalize="index").reindex(columns=VERDICT_ORDER, fill_value=0)
    table["n"] = groups.value_counts()
    return table.round(3)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    checker = ScamChecker()

    test = load_vnphish().query("split == 'test'").reset_index(drop=True)
    test["verdict"] = [checker.check(text).verdict for text in test["text"]]
    by_label = verdict_table(test["verdict"], test["label"])

    reviews = load_real_reviews(split="test")
    review_verdicts = pd.Series([checker.check(text).verdict for text in reviews])
    review_table = review_verdicts.value_counts(normalize=True).reindex(VERDICT_ORDER, fill_value=0).round(3)

    scams = test[test["is_scam"] == 1]
    summary = {
        "Tin lừa đảo bị kết luận 'lừa đảo'": (scams["verdict"] == "lua_dao").mean(),
        "Tin lừa đảo bị bỏ sót ('an toàn')": (scams["verdict"] == "an_toan").mean(),
        "Tin bình thường (VNPhish) bị kết luận 'lừa đảo'":
            (test.query("is_scam == 0")["verdict"] == "lua_dao").mean(),
        "Bình luận thật bị kết luận 'lừa đảo'": (review_verdicts == "lua_dao").mean(),
        "Tỉ lệ phải chuyển người duyệt (VNPhish test)": (test["verdict"] == "chua_chac").mean(),
    }
    # SMS thật hay viết không dấu: bỏ dấu cả tập test rồi đo lại
    plain_verdicts = pd.Series([checker.check(remove_accents(text)).verdict for text in test["text"]])
    is_scam = test["is_scam"] == 1
    summary |= {
        "KHÔNG DẤU: tin lừa đảo bị kết luận 'lừa đảo'": (plain_verdicts[is_scam] == "lua_dao").mean(),
        "KHÔNG DẤU: tin lừa đảo bị bỏ sót ('an toàn')": (plain_verdicts[is_scam] == "an_toan").mean(),
        "KHÔNG DẤU: tin bình thường bị kết luận 'lừa đảo'": (plain_verdicts[~is_scam] == "lua_dao").mean(),
    }
    for name, value in summary.items():
        print(f"{name}: {value:.1%}")

    missed = scams[scams["verdict"] == "an_toan"]["text"].head(10)
    write_report(by_label, review_table, len(reviews), summary, missed)


def write_report(by_label, review_table, n_reviews, summary, missed):
    lines = [
        "# Đánh giá bộ kiểm tra gộp (model + công cụ điều tra)",
        "",
        "File này do `python -m src.evaluate_checker` tự sinh ra. Đừng sửa tay.",
        "",
        "## Tóm tắt",
        "",
        "| Chỉ số | Giá trị |",
        "| --- | ---: |",
        *[f"| {name} | {value:.1%} |" for name, value in summary.items()],
        "",
        "## Kết luận theo nhãn thật (VNPhish test, mỗi dòng cộng lại = 100%)",
        "",
        by_label.to_markdown(),
        "",
        f"## Bình luận mua sắm thật, bình thường ({n_reviews:,} bình luận)",
        "",
        review_table.to_frame("tỉ lệ").to_markdown(),
        "",
        "## Tin lừa đảo bị bỏ sót (tối đa 10)",
        "",
        *[f"- {text[:200]}".replace("\n", " ") for text in missed],
        "",
    ]
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Đã ghi báo cáo vào {REPORT_PATH}")


if __name__ == "__main__":
    main()
