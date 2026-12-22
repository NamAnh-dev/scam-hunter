# Scam Hunter – "Lừa được AI không?"

> Hệ thống kiểm tra tin nhắn và đường link lừa đảo cho người Việt.
> Hai model nhỏ chấm điểm, một "điều tra viên" chạy từng công cụ kiểm tra và ghi lại bằng chứng,
> thiếu bằng chứng thì chuyển người duyệt. Kèm trò chơi: bạn bè viết tin nhắn lừa để thử qua mặt AI.

**In English:** Scam Hunter checks Vietnamese text messages and links for scams. Two small models (character TF-IDF + Logistic Regression for messages, URL features for links) and an 8-tool rule-based investigator add up scored evidence; uncertain cases go to a human review queue. On the VNPhish test set the combined checker flags 80.5% of scam messages, misses 1.3%, wrongly flags 3.0% of normal messages (73.4% / 1.9% / 1.5% when the same messages are written without accents, up from 35.1% / 20.8% / 0% before adversarial testing) and sends 15.0% to human review. Includes a Streamlit app with a "Can you fool the AI?" game, a FastAPI API and an MCP server. Python, 150 tests.

**Trạng thái:** bản MVP chạy được: web app 3 tab (Streamlit), API (FastAPI),
MCP server cho AI gọi công cụ điều tra. Đã đo trên dữ liệu thật; 150 test, `ruff` không báo lỗi.
Chưa có: so sánh LLM agent với điều tra viên luật cố định, Langfuse, deploy (xem "Bước tiếp theo").

## Kết quả chính: bộ kiểm tra gộp

Đo bằng `python -m src.evaluate_checker` ([`reports/checker_eval.md`](reports/checker_eval.md)):

| Chỉ số | Giá trị |
| --- | ---: |
| Tin lừa đảo bị kết luận "lừa đảo" (VNPhish test) | 80,5% |
| Tin lừa đảo bị bỏ sót ("an toàn") | 1,3% |
| Tin bình thường (VNPhish) bị kết luận "lừa đảo" | 3,0% |
| Bình luận mua sắm thật bị kết luận "lừa đảo" | 0,0% |
| Tỉ lệ phải chuyển người duyệt | 15,0% |
| **Cùng tập test, bỏ hết dấu:** bắt được / bỏ sót / báo nhầm | 73,4% / 1,9% / 1,5% |

**Ba lỗ hổng tìm ra khi thử tấn công chính hệ thống (22/12), đã sửa và có test:**

| Lỗ hổng | Trước | Sau |
| --- | --- | --- |
| Tin viết **không dấu** làm các luật tiếng Việt không khớp | bắt 35,1%, bỏ sót 20,8% | sửa luật: 54,5% / 13,0%; train thêm bản bỏ dấu: **73,4% / 1,9%** |
| Chỉ xét **5 link đầu**: đặt 5 link sạch trước link xấu là lọt | "an toàn" | xét link lạ trước; còn link chưa xét thì không bao giờ kết luận "an toàn" |
| Tin **thật** "thông báo mã OTP của quý khách là..." bị coi là đòi mã | báo nhầm 6,1% | 3,0% (đổi lại bắt được 81,2% → 80,5%, kém 1 tin) |

Bản v4 của model tin nhắn học thêm bản bỏ dấu của **cả hai lớp**. Nếu chỉ thêm cho tin lừa đảo, model sẽ học
"không dấu = lừa đảo", lại thêm một đường tắt. Tin có dấu không đổi kết quả. Lưu ý: "không dấu" ở đây do máy bỏ dấu,
chưa có cách viết tắt và sai chính tả của người thật.

Ngưỡng điểm và trọng số công cụ do mình đặt bằng phán đoán, không chỉnh theo tập test.
Hai tin lừa bị bỏ sót trên test thuộc kiểu "tải app OTP giả" và "cài app điều khiển màn hình".
Mình cố ý không thêm luật cho hai kiểu này vì chỉ thấy chúng trên test; đây là việc cho vòng sau,
dựa trên dữ liệu khác (ví dụ tin thu được từ trò chơi).

## Kết quả model link: PR-AUC 0.92, nhưng chủ yếu nhờ đuôi `.vn`

Dữ liệu PhishVN (36.261 link sau khi bỏ trùng) có thành phần rất lệch:

| Nhóm tên miền | Bình thường | Lừa đảo |
| --- | ---: | ---: |
| `.gov.vn`, `.edu.vn` | 7.078 | 6 |
| `.vn` khác | 2.974 | 535 |
| không phải `.vn` | 6.300 | 19.368 |

Kết quả trên test (ngưỡng chọn trên validation). PR-AUC "trong nhóm" so với dòng `random`:

| Model | PR-AUC tổng | PR-AUC trong nhóm `.vn` | PR-AUC trong nhóm khác | Bắt được lừa đảo `.vn` | Báo nhầm web nước ngoài |
| --- | ---: | ---: | ---: | ---: | ---: |
| Luật đơn giản | 0.554 | 0.316 | 0.798 | 100% | 100% |
| Logistic Regression | **0.924** | **0.504** | **0.928** | 36% | 86% |
| Gradient Boosting | 0.908 | 0.196 | 0.915 | 6% | 87% |
| Gradient Boosting + cân bằng theo nhóm | 0.837 | 0.131 | 0.910 | 62% | 83% |
| random (tham chiếu) | 0.423 | 0.029 | 0.745 | – | – |

Đọc bảng này thế nào:
- PR-AUC tổng 0.92 nghe rất tốt, nhưng chia theo nhóm mới thấy: model gần như coi "đuôi `.vn` = an toàn".
  Gradient Boosting chỉ bắt được 6% link lừa đảo đuôi `.vn`, ví dụ
  `vpbank.hotrokhachhang-khuyenmaithethang11.com.vn`. Trong khi đó, web nước ngoài bình thường bị báo nhầm khoảng 86%.
- Logistic Regression xếp hạng tốt nhất trong cả hai nhóm (0.504 so với random 0.029 trong nhóm `.vn`).
- Cân bằng trọng số theo nhóm giúp bắt được nhiều link lừa đảo `.vn` hơn (6% lên 62%), nhưng xếp hạng kém đi.
  Đây là đánh đổi, chưa phải lời giải.
- Model được chọn tự động theo validation là Gradient Boosting, nhưng trên test thì Logistic Regression tốt hơn.
  Validation và test không đồng ý với nhau vì nhóm lừa đảo `.vn` rất nhỏ, nên con số dao động mạnh.

**Ablation: bỏ hẳn đặc trưng đuôi tên miền thì sao?** (`python -m src.url_ablation`,
[`reports/url_ablation.md`](reports/url_ablation.md)). Cùng dữ liệu, cùng cách chia, chỉ bỏ `is_vn_domain` và
`has_suspicious_tld`:

| Logistic Regression | PR-AUC tổng | PR-AUC trong nhóm `.vn` | Bắt được lừa đảo `.vn` | Báo nhầm web nước ngoài |
| --- | ---: | ---: | ---: | ---: |
| Tất cả đặc trưng | 0.924 | 0.504 | 36% | 86% |
| Bỏ đặc trưng đuôi tên miền | 0.910 | 0.490 | 41% | 69% |

Bỏ cờ đuôi tên miền chỉ làm PR-AUC tổng giảm nhẹ, nhưng bắt được nhiều link lừa đảo `.vn` hơn và báo nhầm web nước
ngoài ít hơn hẳn (Gradient Boosting: bắt được 6% → 22%). Còn PR-AUC trong nhóm `.vn` gần như không đổi (~0,49):
thông tin "đuôi `.vn`" vẫn lọt qua các đặc trưng khác (số dấu chấm, số tên miền con của `.com.vn`). Gốc của vấn đề
là **thành phần dữ liệu** (đuôi tên miền gần như quyết định nhãn), không chỉ nằm ở một cột.

**Kết luận:** chỉ nhìn chuỗi ký tự của link thì không đủ. Một link lừa đảo `.com.vn` trông rất giống web
doanh nghiệp Việt bình thường. Cần thêm bằng chứng như tuổi tên miền, nội dung trang. Đó chính là việc
của agent điều tra ở tuần 5–8. Chi tiết: [`reports/url_baseline.md`](reports/url_baseline.md).

Lưu ý trung thực: lần chạy đầu, mình đã nhìn các link bị bỏ sót trên test rồi mới thêm tên ngân hàng
và từ khoá (`hotro`, `khachhang`, `uudai`...). Vì vậy kết quả test sau khi thêm hơi lạc quan.
Từ lần sau, báo cáo chỉ in ví dụ lỗi trên validation.

## Kết quả nổi bật: model 99% "giỏi" nhưng báo nhầm 99% văn bản thật

Model tin nhắn (TF-IDF ký tự + Logistic Regression) trên test của VNPhish:

| Phiên bản | PR-AUC (test VNPhish) | F1 (test VNPhish) | Bình luận thật bị báo nhầm |
| --- | ---: | ---: | ---: |
| Luật: có link | 0.852 | 0.824* | 100% |
| Luật: từ khoá | 0.816 | 0.824* | 100% |
| v1: TF-IDF + LR | 1.000 | 0.993 | **99.3%** |
| v2: + chuẩn hoá SĐT và số tiền | 1.000 | 0.993 | 99.4% |
| v3: + 2.000 bình luận thật làm ví dụ "bình thường" | 1.000 | 0.993 | 0.0%** |
| **v4: + bản bỏ dấu của mọi ví dụ train (đang dùng)** | 1.000 | 0.993 | 0.0%** |

Khác biệt của v4 chỉ thấy khi bỏ dấu tập test: recall của riêng model tăng từ **0,597 (v3) lên 0,974 (v4)**, precision vẫn 1,0.

\* Với luật, ngưỡng có F1 cao nhất là "báo tất cả là lừa đảo", vì 70% tin nhắn test là lừa đảo.
Nên so luật bằng PR-AUC.
\*\* Lạc quan: v3 đã được học từ bình luận cùng nguồn (phần train), nên 0% chưa chứng minh được
model hoạt động tốt trên tin nhắn bình thường thật (SMS ngân hàng, giao hàng...).

**Chuyện gì đã xảy ra?** Bản v1 gần như hoàn hảo trên test, nhưng gặp 2.867 bình luận mua sắm thật,
bình thường, thì báo nhầm 99,3%. Nhìn các mẩu ký tự model dựa vào nhiều nhất:

| Nhãn | v1 dựa vào | Vì sao là "đường tắt" |
| --- | --- | --- |
| Giả danh ngân hàng | `xx`, `xxx` | Bản public của VNPhish che số điện thoại bằng chữ x (`09xx.xxx.xxx`), và 35% tin lừa ngân hàng có số bị che, so với 1% tin bình thường |
| Bình thường | `,000`, `vnd` | Tin bình thường do AI viết hay ghi tiền kiểu `5,000,000 VND` |
| Lừa qua Zalo | `anh/chị`, `; ` | Văn phong của AI đã viết nhãn này |

Ngoài ra, nhãn "bình thường" của VNPhish gần như chỉ gồm thông báo ngân hàng, nên mọi văn bản khác bị coi là đáng ngờ.
Bản v2 bỏ được đường tắt `xxx` nhưng chưa đủ; bản v3 thêm văn bản thật làm ví dụ bình thường.

Lỗi tìm ra sau (21/12, nhờ regression test): bản v2 đổi số đã che thành `[PHONE]`, nhưng 107 tin trong VNPhish vốn đã
có sẵn chữ `[PHONE]` và bị viết thường thành `[phone]`, còn số thật người dùng dán vào (được `src/pii.py` che thành
`[PHONE]` rồi viết thường) cũng thành `[phone]`. Vectorizer dùng hàm chuẩn hoá làm bước tiền xử lý nên không tự viết
thường lần nữa: model thấy **hai token khác nhau cho cùng ý "có số điện thoại"**, và dấu hiệu học từ số đã che
không dùng được với tin thật. Đã gộp về một token, train lại: các số ở bảng trên không đổi, macro F1 4 nhãn
0,982 → 0,987. Test `test_masked_and_real_phone_numbers_look_the_same_to_the_model` khoá lỗi này lại.

**Bài học:** điểm cao trên dữ liệu do AI tạo không nói lên nhiều. Phải kiểm tra trên dữ liệu thật,
và nhìn xem model đang dựa vào đâu. Chi tiết: [`reports/text_baseline.md`](reports/text_baseline.md).

## Cách hoạt động

```
Tin nhắn ─► Che SĐT/email/STK ─► Model tin nhắn ──────────────┐
                │                                              │
                └─► Tìm link ─► Model link + 4 công cụ link ────┼─► Cộng điểm bằng chứng ─► Kết luận
                                                               │      ≥ 3 : Lừa đảo
                    3 công cụ nội dung (đòi OTP? mồi tiền? ────┘      ≤ 0 : Có vẻ an toàn
                    hối thúc?)                                         1–2 : Chưa chắc → người duyệt
```

| Công cụ (`src/investigator.py`) | Điểm |
| --- | ---: |
| Đòi mã OTP / mật khẩu / từ khôi phục ví | +3 |
| Tên ngân hàng gắn vào web không chính thức | +3 |
| Tên miền nhái web thật (`vietcornbank.com.vn`) | +3 |
| Mồi tiền bạc ("việc nhẹ lương cao", "hoa hồng") | +2 |
| Model tin nhắn chấm ≥ 90% / ≥ 70% / ≤ 20% | +2 / +1 / −1 |
| Link kỹ thuật đáng ngờ (đuôi lạ, rút gọn, IP...) | +1 đến +2 |
| Lời lẽ hối thúc ("ngay", "bị khóa") | +1 |
| Model link chấm ≥ 90% | +1 |
| Link tới web chính thức / web lớn | −1 |
| Câu dặn "không cung cấp mã cho ai" | −2 |

Vì sao model chỉ là một nguồn bằng chứng với trọng số vừa phải? Vì các phép đo ở trên cho thấy
cả hai model đều học "đường tắt". Các công cụ thì dễ giải thích và có test riêng.

## Chạy thử (khoảng 2 phút)

```powershell
cd scam-hunter
pip install -r requirements.txt
python -m streamlit run app/streamlit_app.py
```

Trình duyệt tự mở http://localhost:8501. Thử 3 tab:

| Tab | Làm gì |
| --- | --- |
| Kiểm tra tin nhắn | Dán tin nhắn → kết luận (Lừa đảo / Chưa chắc / Có vẻ an toàn), danh sách bằng chứng có điểm, nhật ký điều tra từng bước |
| Lừa được AI không? | Viết tin lừa đảo để qua mặt AI. Qua mặt được thì chờ trọng tài duyệt mới được tính điểm, có bảng xếp hạng |
| Hàng chờ duyệt | Người duyệt quyết định các tin máy "chưa chắc" và các tin trong trò chơi. Nhãn được lưu để train lại |

Model đã train nằm trong `models/` (không đưa lên GitHub). Nếu chưa có, chạy `python -m src.train_text`
và `python -m src.train_url` trước (cần dữ liệu, xem phần "Dữ liệu").

## Train lại model và chạy test

```bash
pip install -r requirements.txt
pytest -v                      # chạy test
ruff check .                   # kiểm tra chất lượng code
python -m src.train_text       # train model tin nhắn -> reports/text_baseline.md
python -m src.train_url        # train model link     -> reports/url_baseline.md (cần PhishVN)
```

## Dùng với AI qua MCP

MCP (Model Context Protocol) là chuẩn chung để AI gọi công cụ bên ngoài. Server của project đưa ra 4 công cụ
chỉ đọc (không mở web, không gửi gì ra mạng, luôn che thông tin cá nhân):

| Công cụ | Làm gì |
| --- | --- |
| `check_message` | Kiểm tra toàn diện một tin nhắn (2 model + 8 công cụ), trả về kết luận và bằng chứng |
| `investigate_link` | Điều tra một đường link: web chính thức? giả danh? tên miền nhái? |
| `check_text_signals` | Đọc nội dung: đòi OTP? mồi tiền? hối thúc? |
| `redact_personal_info` | Che số điện thoại, email, số tài khoản |

Kết nối với Claude Code (gõ trong terminal):

```powershell
claude mcp add scam-hunter -- python <đường dẫn tới thư mục>/scam-hunter/app/mcp_server.py
```

Hoặc Claude Desktop: thêm vào file cấu hình `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "scam-hunter": {
      "command": "python",
      "args": ["<đường dẫn tới thư mục>/scam-hunter/app/mcp_server.py"]
    }
  }
}
```

Sau đó hỏi Claude kiểu: *"Dùng scam-hunter kiểm tra giúp tin nhắn này: ..."*. Claude sẽ tự chọn công cụ,
đọc bằng chứng và giải thích lại. Đã kiểm tra: khởi động server qua stdio và gọi `check_message` giống hệt
cách Claude gọi, kết quả đúng.

## Dữ liệu

| Bộ dữ liệu | Nguồn | Giấy phép | Dùng cho | Đặt ở |
| --- | --- | --- | --- | --- |
| PhishVN v3.1.1 | Mendeley Data `b97hxbxtpd` v5 | CC BY 4.0 | Model link | `data/raw/phishvn/dataset_url.csv` |
| VNPhish | Hugging Face `wikiepeidia/vnphish-dataset` | CC BY-NC 4.0 | Model tin nhắn | `data/raw/vnphish/` |
| ViSpamReviews | Hugging Face `visolex/ViSpamReviews` | xem trang gốc | Văn bản thật để kiểm tra báo nhầm | `data/raw/visolex_spam/` |

PhishVN phải tải bằng tay: vào https://data.mendeley.com/datasets/b97hxbxtpd/5, tải
`PhishVN_v3.1.1_open.zip` (6,39 MB), giải nén, chép `dataset_url.csv` vào `data/raw/phishvn/`.
Hai lưu ý từ tác giả mà code đã làm theo: dùng cách chia có sẵn (theo thời gian và tên miền, tránh rò rỉ),
và bỏ `http(s)://` trước khi tính đặc trưng, vì có https hay không là do cách thu thập.

VNPhish là tin nhắn do AI viết dựa trên cảnh báo lừa đảo thật, không phải tin nhắn thật,
và giấy phép không cho dùng thương mại.

## Ví dụ dùng trong code

```python
from src.pii import redact_pii
redact_pii("Goi 0912345678 hoac vao vcb-xacminh.com").text
# 'Goi [PHONE] hoac vao vcb-xacminh.com'

from src.url_features import extract_url_features
f = extract_url_features("https://vietcombank.com.vn.abc.xyz/login")
f["brand_not_official"]   # 1 -> có chữ "vietcombank" nhưng web thật là abc.xyz
```

## Cấu trúc

```
scam-hunter/
├── app/            # giao diện Streamlit + API FastAPI
├── src/            # code chính, mỗi file một việc
├── tests/          # test cho từng file trong src/
├── reports/        # kết quả do script tự sinh
├── models/         # model đã train (không đưa lên GitHub)
├── data/           # dữ liệu + database app (không đưa lên GitHub)
└── study_vi/       # ghi chú học bằng tiếng Việt
```

## Từng file làm gì

| Phần | File | Làm gì |
| --- | --- | --- |
| Che thông tin cá nhân | `src/pii.py` | Che số điện thoại, email, số tài khoản. Giữ nguyên tên miền trong link (bằng chứng), vẫn che số trong đường dẫn. |
| Đặc trưng URL | `src/url_features.py` | Biến 1 link thành 19 con số (độ dài, số dấu gạch, có tên ngân hàng mà không phải web thật...). |
| Đọc dữ liệu link | `src/data.py` | Đọc PhishVN, bỏ dòng trùng, dùng đúng cách chia train/val/test của tác giả. |
| Model link | `src/url_model.py`, `src/train_url.py` | So luật, LR, Gradient Boosting, và bản cân bằng theo nhóm; đo theo từng nhóm tên miền. |
| Ablation model link | `src/url_ablation.py` | Bỏ từng nhóm đặc trưng (đuôi tên miền, thương hiệu) rồi đo lại, ghi `reports/url_ablation.md`. |
| Đọc dữ liệu tin nhắn | `src/messages.py` | Đọc VNPhish (kèm điểm chấm chất lượng) và bình luận thật từ ViSpamReviews. |
| Model tin nhắn | `src/text_model.py`, `src/train_text.py` | TF-IDF ký tự + LR, chuẩn hoá văn bản, so 3 phiên bản. |
| Điều tra viên | `src/investigator.py` | 8 công cụ kiểm tra, mỗi công cụ trả về một bằng chứng có điểm. |
| Bộ kiểm tra gộp | `src/checker.py`, `src/evaluate_checker.py` | Gộp 2 model và các công cụ, ghi nhật ký từng bước, ra kết luận. |
| Lưu trữ | `src/storage.py` | SQLite: hàng chờ duyệt, kết quả trò chơi, nhãn từ người duyệt. |
| Giao diện web | `app/streamlit_app.py` | Giao diện 3 tab viết bằng Streamlit (100% Python). |
| API | `app/main.py` | API FastAPI cho chương trình khác gọi vào; xem `/docs` khi chạy `python -m uvicorn app.main:build_default_app --factory`. |
| MCP server | `app/mcp_server.py` | 4 công cụ chỉ-đọc cho AI gọi: kiểm tra tin nhắn, điều tra link, đọc nội dung, che thông tin cá nhân. |
| Test | `tests/` | 150 test, chạy bằng `pytest` (hầu hết dùng dữ liệu và model giả; 3 test giao diện cần model thật, tự bỏ qua nếu chưa có). |

## Nguyên tắc an toàn

- Che thông tin cá nhân trước mọi bước xử lý khác; không lưu tin nhắn gốc.
- Agent (sau này) không đăng nhập, không gửi form, không nhập OTP vào trang nghi lừa đảo.
- Kết quả chỉ là cảnh báo, không phải kết luận chắc chắn.

## Giới hạn đã biết

- Model tin nhắn mới chỉ được chấm trên tin nhắn do AI viết và bình luận mua sắm. Chưa có tin nhắn
  bình thường thật (SMS ngân hàng, giao hàng, tin nhắn bạn bè) để đo báo nhầm. Trò chơi
  "Lừa được AI không?" sẽ thu thêm dữ liệu thật.
- Bản v3 học "bình luận mua sắm = bình thường", nên có thể vẫn nghi oan tin nhắn ngân hàng thật.
- Thử nhanh bằng tay 8 tin nhắn tự viết (không phải phép đo thống kê): v3 bắt được tin giả danh ngân hàng
  có link lạ, không nghi oan 5 tin bình thường, nhưng bỏ sót 2 tin lừa ngắn kiểu nói chuyện
  ("làm nhiệm vụ like video", "gửi em mã 6 số để lấy lại zalo"). Đây đúng là loại tin trò chơi cần thu thêm.
- Số tiền viết liền từ 8 chữ số (ví dụ `15000000đ`) bị che nhầm thành `[ACCOUNT]`. Viết `15.000.000đ` thì không bị.
- Chưa che tên người và địa chỉ (cần model nhận diện thực thể, để sau).
- Giả thuyết "link lừa đảo hay có đường dẫn dài" đã kiểm tra và sai: trong PhishVN gần như
  link nào cũng chỉ là tên miền (dưới 1% có đường dẫn). Đường tắt thật sự là đuôi `.vn` và `www.`
  (46% link lừa đảo có `www.` so với 0,6% link bình thường; code đã bỏ `www.` trước khi tính đặc trưng).
- Model link không phân biệt tốt web nước ngoài bình thường với web lừa đảo nước ngoài ở ngưỡng hiện tại.
- Danh sách tên miền chính thức của ngân hàng trong `url_features.py` là tự soạn, cần đối chiếu lại.
- Người duyệt chưa có đăng nhập: ai mở app cũng duyệt được. Chỉ nên chạy trên máy mình hoặc mạng nội bộ.
- Điều tra viên hiện là các luật cố định; chưa kiểm tra tuổi tên miền hay nội dung trang web.

## Bước tiếp theo

1. Cho 5–10 người bạn chơi "Lừa được AI không?", duyệt các tin, rồi đo lại model trên tin người thật viết.
2. Đã có MCP server. Bước tiếp: chạy một LLM agent gọi các công cụ này trên cùng bộ test và so với
   điều tra viên luật cố định (độ chính xác, số lần gọi công cụ, thời gian, chi phí). Cần API key của một dịch vụ LLM.
3. Thêm công cụ an toàn: tra tuổi tên miền (RDAP/WHOIS), không bao giờ mở trang lừa đảo trực tiếp.
4. Theo dõi từng lần chạy bằng Langfuse, đóng gói Docker, deploy.

## Giấy phép

Code dùng giấy phép [MIT](LICENSE). Dữ liệu và model bên thứ ba giữ giấy phép riêng của nguồn gốc.
