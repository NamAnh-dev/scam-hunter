# Đọc trước – Scam Hunter, tuần 1

File này giúp bạn hiểu code tuần 1 trong khoảng 30–45 phút. Đọc theo thứ tự dưới đây nhé.

---

## 1. Bức tranh lớn

```
Tin nhắn người dùng gửi
        │
        ▼
[1] Che thông tin cá nhân   ← src/pii.py          (tuần 1, đã xong)
        │
        ├── tách link ra ──► [2] Đặc trưng URL ← src/url_features.py (tuần 1, đã xong)
        │                          │
        ▼                          ▼
[3] Model tin nhắn           [4] Model link       (tuần 2–4)
        │                          │
        └────────► [5] Agent điều tra ca khó      (tuần 5–8)
```

Vì sao che thông tin trước tiên? Vì sau này tin nhắn có thể được gửi tới server hoặc LLM.
Che sớm nhất thì các bước sau không bao giờ nhìn thấy số điện thoại hay số tài khoản thật.

---

## 2. Đọc `src/pii.py`

Ý tưởng chính: dùng **regex** (biểu thức chính quy) để tìm mẫu chữ.

| Ký hiệu regex | Nghĩa | Ví dụ |
| --- | --- | --- |
| `\d` | một chữ số | `5` |
| `[\s.-]?` | có thể có 1 dấu cách, chấm hoặc gạch, hoặc không có | `0912.345` |
| `{9,10}` | lặp lại 9 đến 10 lần | |
| `(?<!\d)` | phía trước KHÔNG được là chữ số | tránh bắt giữa một số dài |
| `(?!\d)` | phía sau KHÔNG được là chữ số | |

Ba điểm đáng nhớ để kể khi phỏng vấn:

1. **Thứ tự che quan trọng.** Email trước (vì email chứa tên miền), rồi số điện thoại, rồi số tài khoản.
2. **Không che link.** Link là bằng chứng lừa đảo. Hàm `split_by_urls` tách link ra để bảo vệ.
3. **Đánh đổi có chủ đích.** Số tài khoản không cho phép dấu chấm, để số tiền `50.000.000` không bị che. Cái giá: `15000000` viết liền thì bị che nhầm. Có test ghi lại giới hạn này.

---

## 3. Đọc `src/url_features.py`

Mỗi đặc trưng là một câu hỏi người cẩn thận hay tự hỏi khi thấy link lạ:

| Đặc trưng | Câu hỏi |
| --- | --- |
| `brand_not_official` | Link có chữ "vietcombank" nhưng web thật lại không phải vietcombank.com.vn? |
| `num_subdomains` | Có nhiều tầng trước tên miền gốc không? (`vietcombank.com.vn.abc.xyz`) |
| `has_suspicious_tld` | Đuôi có phải loại rẻ tiền hay bị lạm dụng (.xyz, .top...) không? |
| `has_at_symbol` | Có dấu `@` không? Trình duyệt bỏ qua phần trước `@`. |
| `is_shortener` | Có phải link rút gọn (bit.ly...) che mất địa chỉ thật không? |

Khái niệm quan trọng nhất: **tên miền gốc** (registered domain), hàm `get_registered_domain`.
Kẻ lừa đảo hay đặt tên thật ở **đầu** link: `vietcombank.com.vn.abc.xyz`. Nhưng thứ quyết định web
thuộc về ai là phần **cuối**: `abc.xyz`.

---

## 4. Đọc test

Mở `tests/test_pii.py` và `tests/test_url_features.py`. Mỗi test là một ví dụ "đầu vào → kết quả mong đợi".
Đọc test là cách nhanh nhất để hiểu hàm làm gì.

`@pytest.mark.parametrize` = chạy cùng một test với nhiều đầu vào khác nhau, đỡ phải viết lặp.

Chạy thử:

```bash
cd scam-hunter
pytest -v
```

---

## 5. Bài tập nhỏ (tự làm để nhớ lâu)

1. Thêm đặc trưng `num_slashes` (số dấu `/` trong link) vào `url_features.py`.
   Nhớ thêm tên vào `FEATURE_NAMES` và viết 1 test. Chạy `pytest` xem có qua không.
2. Thử `redact_pii("Zalo 0912 345 678 nha")`. Kết quả có đúng không? Vì sao?
3. Nghĩ xem: làm sao để `15000000đ` không bị che nhầm? (Gợi ý: nhìn ký tự ngay sau dãy số.)

---

## 6. Bài học lớn nhất tuần 2: "đường tắt" (shortcut learning)

Đọc `reports/text_baseline.md` cùng lúc với phần này.

Model tin nhắn bản đầu đạt PR-AUC 1.000 trên test, nghe rất giỏi. Nhưng khi đưa 2.867 bình luận
mua sắm thật (bình thường) vào, nó báo **99,3% là lừa đảo**. Vì sao?

1. **Nhìn trọng số** (`top_features` trong `src/text_model.py`): model dựa vào mẩu `xxx`.
   Hoá ra tác giả che số điện thoại bằng chữ x, và tin lừa đảo có số điện thoại nhiều hơn hẳn.
   Model học "có xxx = lừa đảo", chứ không học nội dung.
2. **Nhìn dữ liệu**: nhãn "bình thường" chỉ toàn thông báo ngân hàng, nên cái gì không giống
   thông báo ngân hàng đều bị coi là đáng ngờ.

Cách sửa, mỗi bước một thay đổi để biết thay đổi nào có tác dụng:
- v2: đổi `09xx.xxx.xxx` thành `[PHONE]`, số tiền thành `[MONEY]` (hàm `normalize_text`). Chưa đủ.
- v3: thêm văn bản thật làm ví dụ "bình thường". Báo nhầm giảm còn 0%, nhưng con số này **lạc quan**
  vì model đã thấy bình luận cùng nguồn khi train.

Ba thói quen rút ra:
- Điểm cao bất thường (gần 100%) là tín hiệu để **nghi ngờ**, không phải để vui.
- Luôn thử model trên dữ liệu **khác nguồn** với dữ liệu train.
- Luôn xem model **dựa vào đâu** (trọng số, ví dụ sai).

Bài tập: mở `src/train_text.py`, đổi `N_EXTRA_BENIGN` từ 2000 thành 200 rồi chạy lại.
Báo nhầm thay đổi thế nào? Thử viết 5 tin nhắn ngân hàng bình thường (thông báo số dư, OTP thật)
và xem bản v3 có nghi oan không.

---

## 7. Bài học tuần 3: con số tổng che giấu nhóm bị bỏ rơi

Đọc `reports/url_baseline.md` cùng lúc với phần này.

Model link đạt PR-AUC **0.92**. Nhưng khi chia link theo đuôi tên miền:
- Link lừa đảo đuôi `.vn`: Gradient Boosting chỉ bắt được **6%**.
- Web nước ngoài bình thường: bị báo nhầm khoảng **86%**.

Vì sao? Nhìn bảng "Thành phần dữ liệu": 99,9% web `.gov.vn` là bình thường, 75% web không phải `.vn`
là lừa đảo. Cách dễ nhất để đạt điểm cao là **đoán theo đuôi tên miền**, và model đã làm đúng như thế.
Hệ số của Logistic Regression cũng cho thấy: "nhiều dấu chấm" và "đuôi .vn" kéo mạnh về phía an toàn.

Ba công cụ để phát hiện chuyện này (đều có trong `src/`):
1. `recall_by_group` / `false_alarm_by_group`: chia kết quả theo nhóm, xem nhóm nào bị bỏ rơi.
2. `within_group_pr_auc`: PR-AUC tính **trong** từng nhóm, nên không "ăn gian" được bằng cách đoán theo nhóm.
   Nhớ so với dòng `random`: PR-AUC của model đoán bừa bằng đúng tỉ lệ lừa đảo trong nhóm.
3. `group_balanced_weights`: cho mỗi ô (nhóm, nhãn) tổng trọng số bằng nhau khi train.
   Kết quả: bắt được nhiều lừa đảo `.vn` hơn (6% lên 62%), nhưng xếp hạng kém đi. Không có bữa trưa miễn phí.

Một điều nữa: chỉ được xem ví dụ lỗi trên **validation**. Nếu nhìn lỗi trên test rồi sửa đặc trưng,
con số test sẽ đẹp hơn thực tế (mình đã lỡ làm một lần, và ghi rõ trong README).

Bài tập: trong `src/train_url.py`, thử chọn ngưỡng **riêng cho từng nhóm** (`.vn` và không phải `.vn`)
trên validation. Tỉ lệ báo nhầm web nước ngoài thay đổi thế nào?

---

## 8. Web app: đọc theo thứ tự này

1. `src/investigator.py`: mỗi công cụ là một hàm nhỏ, nhận vào link hoặc tin nhắn, trả về `Evidence`
   (mô tả + điểm) hoặc `None`. Đọc kèm `tests/test_investigator.py`.
2. `src/checker.py`: hàm `check()` chạy 5 bước và ghi `steps` (nhật ký). Kết luận chỉ là cộng điểm,
   hàm `decide()` có 6 dòng.
3. `src/storage.py`: SQLite có sẵn trong Python, một bảng `items`. Chú ý câu SQL của `leaderboard`.
4. `app/main.py`: `create_app(checker, storage)` nhận checker và storage từ ngoài vào.
   Nhờ vậy test truyền được model giả (`FakeModel` trong `tests/test_app.py`) và database tạm `:memory:`.
   Đây gọi là **dependency injection**, một câu hỏi phỏng vấn hay gặp.
5. `app/streamlit_app.py`: giao diện viết bằng Streamlit. Điều cần nhớ: Streamlit chạy lại **cả file**
   mỗi lần bấm nút, nên model và database được tạo một lần bằng `@st.cache_resource`.
   Giao diện gọi thẳng `ScamChecker` và `Storage`, dùng lại đúng code đã có test.

Ba quyết định thiết kế nên kể khi phỏng vấn:
- **Model chỉ là một bằng chứng**, vì đã đo thấy model học đường tắt (mục 6 và 7).
- **Trò chơi có trọng tài**: người chơi chỉ được điểm sau khi người duyệt xác nhận tin của họ đúng là lừa đảo.
  Nếu không, ai cũng gõ "hôm nay trời đẹp" để "lừa" AI lấy điểm.
- **Chỉ lưu bản đã che thông tin cá nhân**, và chỉ lưu tin cần người duyệt.

Bài tập: thêm công cụ `check_download_app` (tin nhắn bảo "tải ứng dụng", "cài app") với +2 điểm.
Viết test trước. Rồi chạy `python -m src.evaluate_checker` xem số liệu đổi thế nào, và nghĩ xem
làm vậy có phải là "nhìn trộm" test không (gợi ý: đọc lại README phần kết quả bộ kiểm tra gộp).

---

## 9. MCP server và các lỗi tìm được khi rà soát lại

`app/mcp_server.py` chỉ khoảng 100 dòng: mỗi hàm có `@server.tool(...)` là một công cụ AI gọi được.
Docstring của hàm chính là phần mô tả AI đọc để biết khi nào nên gọi công cụ, nên phải viết rõ ràng.
Test trong `tests/test_mcp_server.py` gọi công cụ đúng như AI gọi (`server.call_tool`).

Khi rà soát lại, mình tìm ra 5 lỗi mà test cũ không bắt được. Mỗi lỗi giờ có một test riêng để không quay lại:

| Lỗi | Vì sao nguy hiểm | Sửa ở |
| --- | --- | --- |
| Chữ tiếng Việt dạng NFD không khớp từ khoá | Copy từ vài nguồn là mọi từ khoá "khóa", "nhiệm vụ"... vô tác dụng | `prepare_text` |
| "Đọc mã OTP cho nhân viên, không chia sẻ cho ai khác" bị coi là an toàn | Kẻ lừa lách luật dễ dàng | `check_sensitive_request` |
| `zalo.me/0912345678` giữ nguyên SĐT | Lộ thông tin cá nhân | `redact_pii` |
| Cùng một link lặp 3 lần bị cộng điểm 3 lần | Kết luận bị thổi phồng | `strongest_per_tool` |
| Nhiều người dùng web cùng ghi SQLite | Lỗi ngẫu nhiên, khó tái hiện | `threading.Lock` trong `storage.py` |

Bài học: test viết cùng lúc với code thường chỉ thử những gì mình đã nghĩ tới. Rà soát lại với câu hỏi
"kẻ lừa đảo / người dùng thật sẽ làm gì khác?" mới tìm ra lỗi.

---

## 10. Câu hỏi phỏng vấn có thể gặp

- *MCP là gì, em dùng để làm gì?* Chuẩn để AI gọi công cụ. Em đưa các công cụ điều tra đã có test
  ra cho Claude gọi, thay vì để AI tự đoán. Công cụ chỉ đọc, không mở web, luôn che thông tin cá nhân.

- *Vì sao project của em cần agent, model không đủ à?* Kể chuyện ở mục 7: chỉ nhìn chuỗi ký tự,
  link lừa đảo `.com.vn` trông y như web doanh nghiệp thật; model bắt được rất ít. Agent cần thêm
  bằng chứng (tuổi tên miền, nội dung trang) cho đúng những ca này.
- *Model của em đạt 99%, có tin được không?* Kể lại chuyện ở mục 6: đạt 99% trên dữ liệu AI tạo
  nhưng báo nhầm 99% văn bản thật, phát hiện nhờ nhìn trọng số, sửa bằng chuẩn hoá và thêm dữ liệu thật.

- *Vì sao em che thông tin cá nhân bằng regex mà không dùng model?*
  Regex nhanh, dễ kiểm tra, đủ tốt cho định dạng cố định như số điện thoại. Tên người thì cần model.
- *Đặc trưng nào em nghĩ mạnh nhất?* Chưa có số liệu, sẽ trả lời bằng kết quả tuần 2.
  (Đừng đoán khi chưa đo!)
