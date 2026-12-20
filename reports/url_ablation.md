# Ablation model link (sinh tự động bởi `python -m src.url_ablation`)

Cùng dữ liệu PhishVN, cùng cách chia train / val / test, chỉ bỏ một nhóm đặc trưng.
Ngưỡng chọn trên validation (F1 cao nhất), các cột còn lại tính trên test.

| Model               | Đặc trưng                  |   PR-AUC tổng |   PR-AUC trong nhóm .vn |   PR-AUC nhóm khác | Bắt được lừa đảo .vn   | Báo nhầm web nước ngoài   |
|:--------------------|:---------------------------|--------------:|------------------------:|-------------------:|:-----------------------|:--------------------------|
| logistic_regression | tất cả đặc trưng           |         0.924 |                   0.504 |              0.928 | 36%                    | 86%                       |
| logistic_regression | bỏ đặc trưng đuôi tên miền |         0.91  |                   0.49  |              0.918 | 41%                    | 69%                       |
| logistic_regression | bỏ đặc trưng thương hiệu   |         0.918 |                   0.476 |              0.924 | 29%                    | 86%                       |
| gradient_boosting   | tất cả đặc trưng           |         0.908 |                   0.196 |              0.915 | 6%                     | 87%                       |
| gradient_boosting   | bỏ đặc trưng đuôi tên miền |         0.895 |                   0.239 |              0.906 | 22%                    | 71%                       |
| gradient_boosting   | bỏ đặc trưng thương hiệu   |         0.903 |                   0.145 |              0.911 | 1%                     | 73%                       |
