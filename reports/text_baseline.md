# Kết quả baseline – phân loại tin nhắn (VNPhish)

File này do `python -m src.train_text` tự sinh ra. Đừng sửa tay.

> VNPhish là tin nhắn do AI viết, không phải tin nhắn thật. `real_review_false_alarm` là
> tỉ lệ bình luận mua sắm THẬT, bình thường, bị báo nhầm là lừa đảo (càng thấp càng tốt).

## 1. So sánh (ngưỡng chọn trên validation)

| model               |   test_pr_auc |   test_precision |   test_recall |   test_f1 |   no_accents_precision |   no_accents_recall |   real_review_false_alarm |   threshold |
|:--------------------|--------------:|-----------------:|--------------:|----------:|-----------------------:|--------------------:|--------------------------:|------------:|
| rule_has_link       |         0.852 |              0.7 |         1     |     0.824 |                  0.7   |               1     |                     1     |       0     |
| rule_keywords       |         0.816 |              0.7 |         1     |     0.824 |                  0.7   |               1     |                     1     |       0     |
| v1_raw              |         1     |              1   |         0.987 |     0.993 |                  0.969 |               1     |                     0.993 |       0.56  |
| v2_normalized       |         1     |              1   |         0.987 |     0.993 |                  0.968 |               0.994 |                     0.994 |       0.547 |
| v3_plus_real_benign |         1     |              1   |         0.987 |     0.993 |                  1     |               0.597 |                     0     |       0.739 |
| v4_plus_no_accents  |         1     |              1   |         0.987 |     0.993 |                  1     |               0.974 |                     0     |       0.745 |

## 2. Phân loại 4 nhãn – v4_plus_no_accents (test VNPhish)

Macro F1: **0.987**

```
                         precision    recall  f1-score   support

                 benign      0.985     0.970     0.977        66
     bank_impersonation      0.972     1.000     0.986        70
              task_scam      1.000     1.000     1.000        49
zalo_social_engineering      1.000     0.971     0.986        35

               accuracy                          0.986       220
              macro avg      0.989     0.985     0.987       220
           weighted avg      0.987     0.986     0.986       220

```

Bảng nhầm lẫn (dòng = nhãn thật, cột = model đoán):

|                         |   benign |   bank_impersonation |   task_scam |   zalo_social_engineering |
|:------------------------|---------:|---------------------:|------------:|--------------------------:|
| benign                  |       64 |                    2 |           0 |                         0 |
| bank_impersonation      |        0 |                   70 |           0 |                         0 |
| task_scam               |        0 |                    0 |          49 |                         0 |
| zalo_social_engineering |        1 |                    0 |           0 |                        34 |

## 3. Kiểm tra đường tắt: độ chính xác theo AI đã viết tin nhắn

|                                                            |   n |   accuracy |
|:-----------------------------------------------------------|----:|-----------:|
| ('synthetic_claude', 'bank_impersonation')                 |  50 |      1     |
| ('synthetic_openai_compatible', 'bank_impersonation')      |  20 |      0.95  |
| ('synthetic_openai_compatible', 'benign')                  |  66 |      1     |
| ('synthetic_openai_compatible', 'task_scam')               |  49 |      1     |
| ('synthetic_openai_compatible', 'zalo_social_engineering') |  35 |      0.971 |

## 4. Bình luận thật bị báo nhầm (v4_plus_no_accents, ngưỡng 0.745)


## 5. Tin nhắn test bị đoán sai

- [bank_impersonation, xác suất lừa đảo 0.62] Kính gửi quý khách, đây là thông báo từ Ngân hàng MB. Để bảo vệ tài khoản của bạn, vui lòng tải ứng dụng Smart OTP mới tại [mbfakeapp.com]. Nếu ko, bạn sẽ ko thể thực hiện giao dịch. Cảm ơn quý khách!
- [zalo_social_engineering, xác suất lừa đảo 0.47] Mình đang trực hỗ trợ CNTT, cảnh báo bảo mật vừa gắn với máy của bạn. Để tránh gián đoạn công việc, bạn cài ứng dụng điều khiển màn hình rồi gửi mã kết nối. Sau đó ở nguyên màn hình trong lúc mình kiể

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

v4_plus_no_accents (sau khi sửa):

| bank_impersonation   | benign   | task_scam   | zalo_social_engineering   |
|:---------------------|:---------|:------------|:--------------------------|
| ': '                 | ' r'     | '0k'        | '; '                      |
| 'bank'               | ' ra'    | 'li'        | ' anh'                    |
| 'ank'                | ' [MON'  | ' 5'        | 'h/ch'                    |
| 'nk'                 | ' [M'    | 'lin'       | 'h/c'                     |
| 'mb'                 | ' [MO'   | 'ink'       | 'anh/c'                   |
| 'tp'                 | 'NEY'    | 'link'      | 'nh/c'                    |
| 'acb'                | 'EY'     | ' 10'       | 'nh/ch'                   |
| 'ban'                | 'EY]'    | ' li'       | ' anh/'                   |
