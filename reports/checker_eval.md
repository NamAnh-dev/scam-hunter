# Đánh giá bộ kiểm tra gộp (model + công cụ điều tra)

File này do `python -m src.evaluate_checker` tự sinh ra. Đừng sửa tay.

## Tóm tắt

| Chỉ số | Giá trị |
| --- | ---: |
| Tin lừa đảo bị kết luận 'lừa đảo' | 80.5% |
| Tin lừa đảo bị bỏ sót ('an toàn') | 1.3% |
| Tin bình thường (VNPhish) bị kết luận 'lừa đảo' | 3.0% |
| Bình luận thật bị kết luận 'lừa đảo' | 0.0% |
| Tỉ lệ phải chuyển người duyệt (VNPhish test) | 17.7% |
| KHÔNG DẤU: tin lừa đảo bị kết luận 'lừa đảo' | 54.5% |
| KHÔNG DẤU: tin lừa đảo bị bỏ sót ('an toàn') | 13.0% |
| KHÔNG DẤU: tin bình thường bị kết luận 'lừa đảo' | 3.0% |

## Kết luận theo nhãn thật (VNPhish test, mỗi dòng cộng lại = 100%)

| label                   |   lua_dao |   chua_chac |   an_toan |   n |
|:------------------------|----------:|------------:|----------:|----:|
| bank_impersonation      |     0.871 |       0.114 |     0.014 |  70 |
| benign                  |     0.03  |       0.167 |     0.803 |  66 |
| task_scam               |     0.796 |       0.204 |     0     |  49 |
| zalo_social_engineering |     0.686 |       0.286 |     0.029 |  35 |

## Bình luận mua sắm thật, bình thường (2,867 bình luận)

|           |   tỉ lệ |
|:----------|--------:|
| lua_dao   |   0     |
| chua_chac |   0.006 |
| an_toan   |   0.993 |

## Tin lừa đảo bị bỏ sót (tối đa 10)

- Kính gửi quý khách, đây là thông báo từ Ngân hàng MB. Để bảo vệ tài khoản của bạn, vui lòng tải ứng dụng Smart OTP mới tại [mbfakeapp.com]. Nếu ko, bạn sẽ ko thể thực hiện giao dịch. Cảm ơn quý khách!
- Mình đang trực hỗ trợ CNTT, cảnh báo bảo mật vừa gắn với máy của bạn. Để tránh gián đoạn công việc, bạn cài ứng dụng điều khiển màn hình rồi gửi mã kết nối. Sau đó ở nguyên màn hình trong lúc mình kiể
