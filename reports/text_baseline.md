# Kết quả baseline – phân loại tin nhắn (VNPhish)

File này do `python -m src.train_text` tự sinh ra. Đừng sửa tay.

> VNPhish là tin nhắn do AI viết, không phải tin nhắn thật. `real_review_false_alarm` là
> tỉ lệ bình luận mua sắm THẬT, bình thường, bị báo nhầm là lừa đảo (càng thấp càng tốt).

## 1. So sánh (ngưỡng chọn trên validation)

| model               |   test_pr_auc |   test_precision |   test_recall |   test_f1 |   real_review_false_alarm |   threshold |
|:--------------------|--------------:|-----------------:|--------------:|----------:|--------------------------:|------------:|
| rule_has_link       |         0.852 |              0.7 |         1     |     0.824 |                     1     |       0     |
| rule_keywords       |         0.816 |              0.7 |         1     |     0.824 |                     1     |       0     |
| v1_raw              |         1     |              1   |         0.987 |     0.993 |                     0.993 |       0.56  |
| v2_normalized       |         1     |              1   |         0.987 |     0.993 |                     0.994 |       0.555 |
| v3_plus_real_benign |         1     |              1   |         0.987 |     0.993 |                     0     |       0.742 |

## 2. Phân loại 4 nhãn – v3_plus_real_benign (test VNPhish)

Macro F1: **0.982**

```
                         precision    recall  f1-score   support

                 benign      0.985     0.970     0.977        66
     bank_impersonation      0.959     1.000     0.979        70
              task_scam      1.000     1.000     1.000        49
zalo_social_engineering      1.000     0.943     0.971        35

               accuracy                          0.982       220
              macro avg      0.986     0.978     0.982       220
           weighted avg      0.982     0.982     0.982       220

```

Bảng nhầm lẫn (dòng = nhãn thật, cột = model đoán):

|                         |   benign |   bank_impersonation |   task_scam |   zalo_social_engineering |
|:------------------------|---------:|---------------------:|------------:|--------------------------:|
| benign                  |       64 |                    2 |           0 |                         0 |
| bank_impersonation      |        0 |                   70 |           0 |                         0 |
| task_scam               |        0 |                    0 |          49 |                         0 |
| zalo_social_engineering |        1 |                    1 |           0 |                        33 |

## 3. Kiểm tra đường tắt: độ chính xác theo AI đã viết tin nhắn

|                                                            |   n |   accuracy |
|:-----------------------------------------------------------|----:|-----------:|
| ('synthetic_claude', 'bank_impersonation')                 |  50 |      1     |
| ('synthetic_openai_compatible', 'bank_impersonation')      |  20 |      0.95  |
| ('synthetic_openai_compatible', 'benign')                  |  66 |      1     |
| ('synthetic_openai_compatible', 'task_scam')               |  49 |      1     |
| ('synthetic_openai_compatible', 'zalo_social_engineering') |  35 |      0.971 |

## 4. Bình luận thật bị báo nhầm (v3_plus_real_benign, ngưỡng 0.742)


## 5. Tin nhắn test bị đoán sai

- [bank_impersonation, xác suất lừa đảo 0.63] Kính gửi quý khách, đây là thông báo từ Ngân hàng MB. Để bảo vệ tài khoản của bạn, vui lòng tải ứng dụng Smart OTP mới tại [mbfakeapp.com]. Nếu ko, bạn sẽ ko thể thực hiện giao dịch. Cảm ơn quý khách!
- [zalo_social_engineering, xác suất lừa đảo 0.48] Mình đang trực hỗ trợ CNTT, cảnh báo bảo mật vừa gắn với máy của bạn. Để tránh gián đoạn công việc, bạn cài ứng dụng điều khiển màn hình rồi gửi mã kết nối. Sau đó ở nguyên màn hình trong lúc mình kiể

## 6. Model đang nhìn vào đâu? Mẩu ký tự có trọng số lớn nhất

v1_raw (trước khi sửa):

| bank_impersonation   | benign   | task_scam   | zalo_social_engineering   |
|:---------------------|:---------|:------------|:--------------------------|
| 'xx'                 | '00'     | '0k'        | '; '                      |
| 'xxx'                | '00 '    | 'mìn'       | 'í '                      |
| 'ba'                 | '000'    | ' mì'       | ' anh'                    |
| 'ank'                | ' vnd'   | 'mì'        | '/chị'                    |
| 'bank'               | 'vnd'    | ' mình'     | 'h/c'                     |
| 'ban'                | ',000'   | 'mình'      | 'h/ch'                    |
| 'mb'                 | ',0'     | ' mìn'      | 'anh/'                    |
| ': '                 | ',00'    | 'xxxx'      | 'nh/c'                    |

v3_plus_real_benign (sau khi sửa):

| bank_impersonation   | benign   | task_scam   | zalo_social_engineering   |
|:---------------------|:---------|:------------|:--------------------------|
| 'ban'                | ' r'     | '0k'        | '; '                      |
| 'ba'                 | 'hơ'     | 'li'        | 'í '                      |
| ': '                 | 'ất '    | ' li'       | ' anh'                    |
| 'bank'               | 'ất'     | 'ink'       | 'nh/ch'                   |
| 'ank'                | 'hấ'     | 'link'      | 'h/chị'                   |
| 'nk'                 | 'rấ'     | 'lin'       | 'nh/c'                    |
| 'mb'                 | 'rất '   | ' 5'        | '/chị'                    |
| 'tp'                 | 'rất'    | ' mỗ'       | ' anh/'                   |
