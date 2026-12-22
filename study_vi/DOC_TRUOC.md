# Hướng dẫn học Scam Hunter (đọc trước khi mở code)

Thời lượng gợi ý: **1 tuần** (tuần 4 của `LO_TRINH_HOC.md`), mỗi buổi 60–90 phút.
Mở kèm 4 file số liệu thật trong `reports/`: `text_baseline.md`, `url_baseline.md`, `url_ablation.md`,
`checker_eval.md`. Mọi con số trong file này lấy từ đó.

Mục tiêu khi học xong: không nhìn code, bạn giải thích được (1) "đường tắt" (shortcut learning) là gì và bạn đã
phát hiện nó 3 lần trong project này thế nào, (2) vì sao một con số tổng (PR-AUC 0,92) che giấu nhóm bị bỏ rơi,
(3) vì sao model chỉ là **một nguồn bằng chứng** trong bộ kiểm tra, (4) MCP server là gì.

---

## 1. Project này trả lời câu hỏi gì?

**Một tin nhắn / đường link tiếng Việt có phải lừa đảo không, và dựa vào bằng chứng gì?**

Không phải một model đoán "có / không", mà là một **bộ kiểm tra gộp**: 2 model (tin nhắn, link) + 8 công cụ điều
tra viết bằng luật, mỗi bằng chứng có điểm, cộng lại ra 3 kết luận: **lừa đảo / chưa chắc / có vẻ an toàn**.
"Chưa chắc" chuyển cho **người duyệt**.

| Kết quả bộ kiểm tra gộp (`checker_eval.md`) | Số |
| --- | ---: |
| Tin lừa đảo (VNPhish test) bị kết luận "lừa đảo" | **80,5%** |
| Tin lừa đảo bị bỏ sót (kết luận "an toàn") | **1,3%** |
| Tin bình thường (VNPhish) bị kết luận "lừa đảo" | 3,0% |
| Bình luận mua sắm **thật** bị kết luận "lừa đảo" | 0,0% (2.867 bình luận) |
| Tỉ lệ phải chuyển người duyệt | 17,7% |

**Lưu ý quan trọng khi kể:** Scam Hunter là *model + công cụ luật + người duyệt*, **không phải** agent LLM.
Project agent thật của bạn là Shop Agent.

## 2. Role hướng tới và kỹ năng project chứng minh

| Role | Kỹ năng | Ở đâu |
| --- | --- | --- |
| **AI Engineer** | Thiết kế hệ thống "model + công cụ + người duyệt", MCP server cho AI gọi công cụ | `checker.py`, `investigator.py`, `app/mcp_server.py` |
| **Data Scientist** | Phát hiện đường tắt, đánh giá theo nhóm, ablation, kiểm tra trên dữ liệu khác nguồn | `train_text.py`, `train_url.py`, `url_ablation.py` |
| ML Engineer | NLP cổ điển (TF-IDF ký tự), đặc trưng URL, API FastAPI, SQLite, test | `text_model.py`, `url_features.py`, `app/main.py`, `storage.py` |
| Mọi role | Bảo vệ thông tin cá nhân (che PII trước mọi bước) | `pii.py` |

## 3. Kiến thức nền cần học (theo thứ tự)

1. **Regex cơ bản** (`\d`, `[...]`, `{m,n}`, `(?<!...)`, `(?!...)`). (regex101.com để thử trực tiếp)
2. **Cấu tạo URL:** scheme, host, tên miền gốc (registered domain), subdomain, path; punycode; link rút gọn.
3. **TF-IDF** và **n-gram ký tự** (vì sao hợp tiếng Việt viết tắt, sai chính tả). (StatQuest không có; đọc scikit-learn
   docs "Text feature extraction")
4. **Logistic Regression** cho văn bản; đọc trọng số để biết model "nhìn" vào đâu.
5. **Gradient Boosting** (HistGradientBoosting) cho đặc trưng dạng bảng.
6. **Precision / recall / F1, PR-AUC**, chọn ngưỡng trên validation (đã học ở Sentinel).
7. **Shortcut learning** và **distribution shift** (dữ liệu test khác nguồn). (Bài "Shortcut learning in deep neural
   networks" – Geirhos et al., 2020, đọc phần tóm tắt và hình 1)
8. **Đánh giá theo nhóm** (slice / subgroup evaluation) và **ablation**.
9. **FastAPI** cơ bản, **SQLite**, khái niệm **dependency injection**.
10. **MCP (Model Context Protocol):** AI gọi công cụ bên ngoài thế nào (đọc trang giới thiệu modelcontextprotocol.io).

## 4. Đọc code theo thứ tự

Với mỗi file, tự trả lời: *nhận gì? trả gì? vì sao cần? test nào bảo vệ nó?*

| # | File | Nhận → trả | Điều cần hiểu | Test bảo vệ |
| --- | --- | --- | --- | --- |
| 1 | `src/pii.py` | văn bản → văn bản đã che `[EMAIL]`, `[PHONE]`, `[ACCOUNT]` | Thứ tự che: email → SĐT → số tài khoản. **Giữ tên miền** của link (bằng chứng) nhưng che phần đường dẫn (`zalo.me/0912...`). Số tiền có dấu chấm không bị che | `test_phone_is_redacted`, `test_url_is_kept_even_with_digits`, `test_phone_inside_link_path_is_redacted_but_domain_is_kept`, `test_known_limitation_plain_money_is_redacted` |
| 2 | `src/url_features.py` | 1 link → 19 đặc trưng số nguyên | Mỗi đặc trưng là một câu hỏi người cẩn thận hay tự hỏi. Khái niệm quan trọng nhất: **tên miền gốc** (`vietcombank.com.vn.abc.xyz` thuộc về `abc.xyz`) | `test_brand_hidden_in_subdomain`, `test_registered_domain`, `test_punycode_host`, `test_weird_url_does_not_crash` |
| 3 | `src/data.py` | CSV PhishVN → bảng sạch + X, y | Dùng cột `split` có sẵn (chia theo thời gian và tên miền), bỏ trùng, **bỏ "http(s)"** vì đó là do cách thu thập | `test_make_xy_excludes_https_feature`, `test_load_maps_labels_and_drops_duplicates` |
| 4 | `src/url_model.py` | đặc trưng → điểm; các hàm đánh giá | Luật → LR → Gradient Boosting. `within_group_pr_auc` (PR-AUC trong từng nhóm), `group_balanced_weights` | `test_within_group_pr_auc_ignores_group_shortcut`, `test_group_balanced_weights_make_each_cell_equal`, `test_pick_threshold_separates_perfect_scores` |
| 5 | `src/train_url.py` | dữ liệu → `reports/url_baseline.md`, `models/url_model.joblib` | Train / val (chọn ngưỡng, chọn model, xem lỗi) / test (chỉ báo cáo). Chọn model theo **PR-AUC trong nhóm**, không theo PR-AUC tổng | `test_domain_group`, `test_recall_by_group`, `test_whole_pipeline_runs_on_fake_data` |
| 6 | `src/url_ablation.py` | → `reports/url_ablation.md` | Bỏ từng nhóm đặc trưng (đuôi tên miền, thương hiệu), train lại, đo lại | `test_drop_features_keeps_order_and_removes_only_the_group`, `test_score_feature_set_on_a_tiny_fake_dataset` |
| 7 | `src/messages.py` | → VNPhish (tin do AI viết, 4 nhãn) + bình luận mua sắm thật | VNPhish chia theo kịch bản gốc (`seed_id`) để câu viết lại cùng kịch bản không nằm ở cả train lẫn test | `test_load_vnphish`, `test_load_real_reviews_keeps_only_normal_reviews` |
| 8 | `src/text_model.py` | văn bản → xác suất lừa đảo | TF-IDF **ký tự 2–5**. `normalize_text` đổi SĐT đã che / thật về **cùng một token** `[PHONE]`, số tiền về `[MONEY]`. `top_features` cho biết model nhìn vào đâu | `test_masked_and_real_phone_numbers_look_the_same_to_the_model`, `test_normalize_text` |
| 9 | `src/train_text.py` | → `reports/text_baseline.md`, `models/text_model.joblib` | 4 phiên bản v1 → v2 → v3 → v4, mỗi bản sửa một vấn đề (v4: học thêm tin bỏ dấu của cả hai lớp). Kiểm tra đường tắt theo "AI nào đã viết tin" | (chạy thật) |
| 10 | `src/investigator.py` | link / tin nhắn → `Evidence(mô tả, điểm)` hoặc `None` | 8 công cụ: 4 cho link (web chính thức, giả danh thương hiệu, tên miền nhái, dấu hiệu kỹ thuật) + 3 cho nội dung (đòi OTP, mồi tiền, hối thúc) + ý kiến 2 model với **trọng số thấp**. `prepare_text` chuẩn hoá Unicode NFC | `test_sensitive_request_is_strong_evidence`, `test_warning_sentence_is_safe_evidence`, `test_scam_request_hidden_behind_a_warning_is_still_caught`, `test_decomposed_unicode_still_matches_keywords`, `test_lookalike_domain` |
| 11 | `src/checker.py` | tin nhắn → `CheckResult` (kết luận, bằng chứng, nhật ký) | 5 bước. `strongest_per_tool`: mỗi công cụ tính **một lần**. `decide`: tổng ≥ 3 lừa đảo, ≤ 0 an toàn, còn lại chưa chắc | `test_decide`, `test_same_link_repeated_is_counted_once`, `test_checker_redacts_phone_before_anything_else`, `test_checker_never_crashes_on_strange_input` |
| 12 | `src/evaluate_checker.py` | → `reports/checker_eval.md` | Đo 3 kết luận trên VNPhish test và bình luận thật; "chưa chắc" không sai nhưng tốn công người duyệt | – |
| 13 | `src/storage.py` | SQLite một bảng `items` | Hàng chờ người duyệt + trò chơi. Chỉ lưu bản **đã che PII**. `threading.Lock` khi nhiều người ghi | `test_storage_review_flow`, `test_storage_is_safe_with_many_threads` |
| 14 | `app/main.py` | API FastAPI 6 endpoint | `create_app(checker, storage)` nhận phụ thuộc từ ngoài → test truyền model giả + DB `:memory:` (**dependency injection**) | `test_api_check`, `test_api_uncertain_message_goes_to_review`, `test_api_game_and_leaderboard` |
| 15 | `app/mcp_server.py` | 4 công cụ chỉ-đọc cho AI | Mỗi `@server.tool` là một công cụ; docstring là mô tả AI đọc. Không mở web, luôn che PII | `test_server_lists_four_read_only_tools`, `test_investigate_link_redacts_phone_in_path` |
| 16 | `app/streamlit_app.py` | giao diện 3 tab | Streamlit chạy lại **cả file** mỗi lần bấm → model, DB tạo một lần bằng `@st.cache_resource` | `test_app_starts_with_three_tabs`, `test_game_then_review_gives_a_point` |

Mẹo: đọc test trước code ở các file 1, 2, 10. Mỗi test là một ví dụ "đầu vào → kết quả mong đợi";
`@pytest.mark.parametrize` = chạy một test với nhiều đầu vào.

## 5. Ý tưởng chính (phải nói được không cần nhìn)

### 5.1. Che thông tin cá nhân trước mọi bước

Tin nhắn có thể đi tới server, LLM, database. Che **sớm nhất** thì các bước sau không bao giờ thấy SĐT, số tài khoản thật.
Ba đánh đổi đáng kể khi phỏng vấn: thứ tự che (email chứa tên miền nên che trước); **không che tên miền** của link
(là bằng chứng) nhưng che đường dẫn; số tài khoản không cho phép dấu chấm để `50.000.000` không bị che — cái giá là
`15000000` viết liền bị che nhầm (có test ghi lại giới hạn này).

### 5.2. Đường tắt lần 1: model tin nhắn "99%" báo nhầm 99% văn bản thật

`text_baseline.md`, bảng 1:

| Phiên bản | PR-AUC test | F1 test | Báo nhầm bình luận thật |
| --- | ---: | ---: | ---: |
| Luật "có link" | 0,852 | 0,824 | 100% |
| v1 (TF-IDF thô) | 1,000 | 0,993 | **99,3%** |
| v2 (đổi SĐT → `[PHONE]`, tiền → `[MONEY]`) | 1,000 | 0,993 | 99,4% |
| v3 (v2 + 2.000 bình luận thật làm "bình thường") | 1,000 | 0,993 | **0%** |
| v4 (v3 + bản bỏ dấu của mọi ví dụ; đang dùng) | 1,000 | 0,993 | **0%** |

Vì sao v1 hỏng: (1) nhìn `top_features` thấy model dựa vào mẩu `xxx` — tác giả che SĐT bằng chữ x, và tin lừa
đảo có SĐT nhiều hơn; (2) nhãn "bình thường" chỉ toàn thông báo ngân hàng, nên cái gì khác kiểu đó đều bị nghi.
v2 chưa đủ, v3 mới sửa — nhưng 0% là **lạc quan** vì model đã thấy bình luận cùng nguồn khi train.
Phân loại 4 nhãn v3: macro F1 **0,987**.

### 5.3. Đường tắt lần 2: PR-AUC 0,92 nhưng gần như không bắt được lừa đảo `.vn`

`url_baseline.md` – thành phần dữ liệu: web `gov/edu .vn` có 7.078 bình thường / **6** lừa đảo; web không phải `.vn`
có 6.300 bình thường / **19.368** lừa đảo. Cách dễ nhất để điểm cao là **đoán theo đuôi tên miền**.

| Model | PR-AUC tổng | PR-AUC trong nhóm .vn | Bắt lừa đảo .vn | Báo nhầm web nước ngoài |
| --- | ---: | ---: | ---: | ---: |
| Logistic Regression | 0,924 | 0,504 | 36% | 86% |
| Gradient Boosting (được chọn) | 0,908 | 0,196 | **6%** | 87% |
| GB cân bằng theo ô (nhóm, nhãn) | 0,837 | 0,131 | 62% | 83% |
| Đoán bừa (tham chiếu) | 0,423 | 0,029 | – | – |

Ba công cụ phát hiện: `recall_by_group` / `false_alarm_by_group`; `within_group_pr_auc` (không ăn gian được bằng
đoán theo nhóm; nhớ so với dòng đoán bừa); `group_balanced_weights` (bắt nhiều `.vn` hơn nhưng xếp hạng kém đi —
không có bữa trưa miễn phí).

**Ablation** (`url_ablation.md`): bỏ cờ đuôi tên miền thì LR bắt lừa đảo `.vn` 36% → 41%, báo nhầm web nước ngoài
86% → 69%; GB 6% → 22%. Nhưng PR-AUC trong nhóm `.vn` vẫn thấp: thiên lệch **vẫn còn qua các đặc trưng host khác**.
Kết luận đúng: chỉ nhìn chuỗi URL không đủ để bắt lừa đảo `.com.vn` → cần bằng chứng khác (công cụ điều tra).

### 5.4. Đường tắt lần 3: lỗi `[PHONE]` / `[phone]` (lệch giữa lúc train và lúc chạy)

Một regression test phát hiện: SĐT đã che trong dữ liệu train và SĐT thật đã che lúc chạy app thành **hai token khác
nhau** (`[PHONE]` và `[phone]` sau khi viết thường), nên tín hiệu "có SĐT" model học được **không bao giờ bật** với tin
thật. Sửa: thống nhất một token, train lại (macro F1 0,982 → 0,987). Test bảo vệ:
`test_masked_and_real_phone_numbers_look_the_same_to_the_model`. Đây là ví dụ kinh điển của **train/serve skew**.

### 5.5. Vì sao model chỉ là một bằng chứng

Đã đo được cả hai model học đường tắt, nên trong `investigator.py` ý kiến model có **trọng số thấp**; công cụ luật dễ
giải thích, dễ kiểm tra, mỗi cái có test. Điểm: +3 dấu hiệu mạnh, +1 yếu, −2 an toàn mạnh, −1 an toàn yếu.
Mỗi công cụ tính một lần (`strongest_per_tool`), nếu không một link lặp 3 lần sẽ bị cộng 3 lần.

### 5.6. Năm lỗi tìm được khi rà soát lại (test cũ không bắt được)

| Lỗi | Vì sao nguy hiểm | Sửa ở |
| --- | --- | --- |
| Chữ tiếng Việt dạng NFD không khớp từ khoá | Copy từ vài nguồn là mọi từ khoá vô tác dụng | `prepare_text` |
| "Đọc mã OTP cho nhân viên, không chia sẻ cho ai khác" bị coi là an toàn | Kẻ lừa lách luật dễ dàng | `check_sensitive_request` |
| `zalo.me/0912345678` giữ nguyên SĐT | Lộ thông tin cá nhân | `redact_pii` |
| Cùng một link lặp 3 lần bị cộng 3 lần | Kết luận bị thổi phồng | `strongest_per_tool` |
| Nhiều người cùng ghi SQLite | Lỗi ngẫu nhiên, khó tái hiện | `threading.Lock` |

Bài học: test viết cùng lúc với code chỉ thử những gì mình đã nghĩ tới; phải hỏi "kẻ lừa đảo / người dùng thật sẽ làm gì khác?".

### 5.7. Ba quyết định thiết kế sản phẩm

- **Người duyệt** cho ca "chưa chắc" (17,7% tin VNPhish test) thay vì ép model quyết.
- **Trò chơi có trọng tài:** người chơi chỉ được điểm sau khi người duyệt xác nhận tin của họ đúng là lừa đảo
  (nếu không ai cũng gõ "hôm nay trời đẹp" để "lừa" AI).
- **MCP server:** đưa đúng các công cụ đã có test cho AI (Claude) gọi, thay vì để AI tự đoán; chỉ đọc, không mở web.

## 6. Đọc số liệu: còn lại những bảng nào?

Các bảng chính đã ở mục 5. Thêm:
- `checker_eval.md` theo nhãn: bắt 88,6% giả danh ngân hàng, 79,6% lừa làm nhiệm vụ, nhưng chỉ **68,6%** lừa qua Zalo
  (28,6% thành "chưa chắc") → nhóm khó nhất. Hai tin bị bỏ sót đều là kịch bản "cài app / gửi mã kết nối".
- `url_baseline.md` recall theo kịch bản: ngân hàng 84,9%, cơ quan nhà nước 80% (thấp hơn thương mại điện tử 96,6%).
  Recall theo độ tin cậy nhãn: nhãn "gold" (đã xác minh kỹ) chỉ 81,2% → ca khó thật thì model kém hơn.
- `text_baseline.md` mục 3: độ chính xác theo AI đã viết tin (Claude / model khác) đều ≥ 95% → chưa thấy model học
  "văn phong của AI viết" (một kiểu đường tắt nữa đã được kiểm tra).

## 7. Chạy lại từ đầu

```powershell
cd D:\Kaggle\Project\scam-hunter
python -m venv venv; .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q                       # 150 test, không cần dữ liệu thật
python -m src.train_text                  # cần VNPhish + ViSpamReviews (xem README)
python -m src.train_url                   # cần PhishVN: data/raw/phishvn/dataset_url.csv
python -m src.url_ablation
python -m src.evaluate_checker
python -m streamlit run app/streamlit_app.py
uvicorn app.main:build_default_app --factory      # API, mở http://127.0.0.1:8000/docs
python -m app.mcp_server                           # MCP server cho Claude
```

File PhishVN bạn đã tải về nằm ở `D:\Inbox\PhishVN_v3.1.1_open.zip` (giải nén `dataset_url.csv` vào `data/raw/phishvn/`).

## 8. Bài tập (dễ → khó)

1. Thử `redact_pii("Zalo 0912 345 678 nha")` và 5 câu tự nghĩ. Kết quả có đúng không? Câu nào che sai?
2. Viết regex bắt SĐT Việt Nam của riêng bạn trên regex101.com, rồi so với `pii.py`.
3. Thêm đặc trưng `num_slashes` vào `url_features.py` (nhớ thêm vào `FEATURE_NAMES`) + 1 test.
4. Lấy 10 link tự nghĩ (ngân hàng thật, link giả kiểu `vietcombank.com.vn.abc.xyz`, bit.ly…), chạy
   `extract_url_features` và giải thích từng đặc trưng bật lên.
5. **Phá có chủ đích:** trong `text_model.normalize_text`, bỏ dòng đổi SĐT về `[PHONE]`. Chạy `pytest`: test nào đỏ?
   Giải thích bằng lời lỗi train/serve skew. (Hoàn tác bằng `git checkout`.)
6. Đổi `N_EXTRA_BENIGN` trong `train_text.py` từ 2000 thành 200, chạy lại. Báo nhầm bình luận thật đổi thế nào?
   Viết 5 tin nhắn ngân hàng bình thường (số dư, OTP thật) xem v3 có nghi oan không.
7. Trong `train_url.py`, chọn ngưỡng **riêng cho từng nhóm** (`.vn` / không `.vn`) trên validation. Báo nhầm web nước
   ngoài đổi thế nào?
8. Thêm công cụ `check_download_app` (tin nhắn bảo "tải ứng dụng", "cài app") +2 điểm, viết test trước. Chạy lại
   `python -m src.evaluate_checker`. Hai tin bị bỏ sót có bị bắt không? Đây có phải "nhìn trộm" test không, vì sao?
9. (Khó) Kết nối MCP server với Claude Code (README mục "Dùng với AI qua MCP"), hỏi Claude kiểm tra 3 tin nhắn,
   xem nó gọi công cụ nào.

## 9. Câu hỏi phỏng vấn có thể gặp (kèm ý trả lời)

- **Model của em đạt 99%, có tin được không?** Không ngay: bản đầu đạt 99% trên tin do AI viết nhưng báo nhầm 99%
  bình luận thật; em phát hiện nhờ nhìn trọng số (mẩu `xxx`), sửa bằng chuẩn hoá và thêm dữ liệu thật.
- **PR-AUC 0,92 sao em vẫn không tin model link?** Vì tính theo nhóm thì chỉ bắt 6% lừa đảo `.vn`: model đoán theo đuôi
  tên miền. Em chọn model bằng PR-AUC trong nhóm và làm ablation để chứng minh.
- **Ablation là gì, em học được gì?** Bỏ từng nhóm đặc trưng rồi đo lại; bỏ cờ đuôi tên miền vẫn không hết thiên lệch
  → chuỗi URL không đủ thông tin, cần bằng chứng khác.
- **Train/serve skew là gì, em gặp chưa?** Có: `[PHONE]` / `[phone]` thành hai token khác nhau; em bắt bằng regression test.
- **Vì sao không chỉ dùng model?** Vì cả hai model đều học đường tắt; công cụ luật dễ giải thích, có test, và cho người
  dùng thấy bằng chứng. Ca không chắc thì người duyệt.
- **Vì sao che PII bằng regex, không dùng model?** Nhanh, dễ kiểm tra, đủ tốt cho định dạng cố định; tên người thì cần model.
- **Dependency injection là gì?** `create_app(checker, storage)` nhận phụ thuộc từ ngoài, nên test truyền model giả và DB tạm.
- **MCP là gì?** Chuẩn để AI gọi công cụ. Em đưa công cụ điều tra đã có test cho Claude gọi; chỉ đọc, luôn che PII.
- **Đây có phải agent không?** Không: là model + luật + người duyệt. Project agent LLM của em là Shop Agent.

## 10. Giới hạn (nói thẳng khi phỏng vấn)

- Tin nhắn VNPhish **do AI viết**, không phải tin nhắn thật; chưa có tin nhắn bình thường thật để đo báo nhầm (chỉ có bình luận mua sắm).
- Báo nhầm 0% trên bình luận thật là lạc quan (cùng nguồn với dữ liệu train thêm).
- Model link vẫn báo nhầm ~87% web nước ngoài bình thường và bắt rất ít lừa đảo `.vn`; bộ kiểm tra dựa vào công cụ luật để bù.
- Chưa so với một agent LLM điều tra (cần API key); chưa kiểm tra tuổi tên miền / nội dung trang thật.
- Ngưỡng điểm (≥ 3, ≤ 0) và trọng số bằng chứng đặt bằng tay.

## 11. Dòng CV mẫu (tiếng Anh)

> **Scam Hunter – Vietnamese scam message & link checker** (Python, scikit-learn, FastAPI, Streamlit, MCP)
> - Built a hybrid scam checker (2 ML models + 8 rule-based investigation tools with evidence scoring and
>   human-in-the-loop review); flags 81% of scam messages with 1.3% missed on the held-out test set.
> - Found shortcut learning: a 0.99-F1 text model flagged 99% of real reviews because it keyed on masked phone
>   numbers ("xxx"); fixed with text normalization and real negative examples.
> - Showed a 0.92 PR-AUC URL model mostly learned "`.vn` = safe" (catching 6–36% of `.vn` phishing) via per-group
>   evaluation and ablation; exposed the tools to LLM agents through an MCP server. 150 tests, CI.

## 12. Tự kiểm tra trước khi sang FakeBill

- ☐ Kể được 3 lần phát hiện đường tắt (xxx, đuôi `.vn`, `[PHONE]`/`[phone]`) và cách phát hiện từng lần.
- ☐ Giải thích được `within_group_pr_auc` và vì sao phải so với dòng đoán bừa.
- ☐ Vẽ được 5 bước của `checker.check()` và quy tắc `decide()`.
- ☐ Giải thích được tên miền gốc và một ví dụ link giả.
- ☐ Làm xong bài tập 1, 5, 8; trả lời trôi 7/9 câu ở mục 9.
- ☐ Nói pitch 30 giây bằng tiếng Anh.
