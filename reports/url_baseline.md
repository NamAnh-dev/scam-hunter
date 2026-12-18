# Kết quả – phân loại link (PhishVN)

File này do `python -m src.train_url` tự sinh ra. Đừng sửa tay.

## Thành phần dữ liệu theo đuôi tên miền (sau khi bỏ trùng)

| domain_group   |   bình thường |   lừa đảo |
|:---------------|--------------:|----------:|
| .vn khác       |          2974 |       535 |
| gov/edu .vn    |          7078 |         6 |
| không phải .vn |          6300 |     19368 |

## So sánh model (ngưỡng chọn trên val)

- `val_group_pr_auc`: PR-AUC tính riêng trong nhóm .vn và nhóm không phải .vn, rồi lấy trung bình (dùng để chọn model).
- `test_pr_auc_vn`, `test_pr_auc_foreign`: PR-AUC trong từng nhóm. So với dòng `random`.
- `recall_vn_phishing`: tỉ lệ link lừa đảo đuôi .vn bị bắt.
- `false_alarm_foreign_benign`: tỉ lệ web nước ngoài bình thường bị báo nhầm.

| model                            |   val_group_pr_auc |   test_pr_auc |   test_pr_auc_vn |   test_pr_auc_foreign |   test_f1 |   recall_vn_phishing |   false_alarm_foreign_benign |   threshold |
|:---------------------------------|-------------------:|--------------:|-----------------:|----------------------:|----------:|---------------------:|-----------------------------:|------------:|
| rule                             |              0.448 |         0.554 |            0.316 |                 0.798 |     0.594 |                1     |                        1     |       0     |
| logistic_regression              |              0.536 |         0.924 |            0.504 |                 0.928 |     0.863 |                0.36  |                        0.86  |       0.449 |
| gradient_boosting                |              0.559 |         0.908 |            0.196 |                 0.915 |     0.854 |                0.058 |                        0.867 |       0.303 |
| gradient_boosting_group_balanced |              0.527 |         0.837 |            0.131 |                 0.91  |     0.819 |                0.616 |                        0.828 |       0.308 |
| random (tham chiếu)              |            nan     |         0.423 |            0.029 |                 0.745 |   nan     |              nan     |                      nan     |     nan     |

Model được chọn (theo `val_group_pr_auc`): **gradient_boosting**. Các bảng dưới dùng model này.

## Recall theo kịch bản giả mạo (test)

| scenario   |    n |   recall |
|:-----------|-----:|---------:|
| other      | 2317 |    0.968 |
| ecommerce  |  262 |    0.966 |
| bank       |  139 |    0.849 |
| social     |   23 |    0.957 |
| delivery   |   22 |    1     |
| gov        |   20 |    0.8   |
| gaming     |   10 |    0.9   |
| telecom    |    6 |    1     |

## Recall theo độ tin cậy nhãn (test)

| tier   |    n |   recall |
|:-------|-----:|---------:|
| bronze | 2313 |    0.97  |
| silver |  417 |    0.935 |
| gold   |   69 |    0.812 |

## Recall theo đuôi tên miền (test)

| domain_group   |    n |   recall |
|:---------------|-----:|---------:|
| không phải .vn | 2713 |     0.99 |
| .vn khác       |   84 |     0.06 |
| gov/edu .vn    |    2 |     0    |

## Báo nhầm theo nguồn link bình thường (test)

| source       |    n |   false_alarm_rate |
|:-------------|-----:|-------------------:|
| tinnhiem_web | 2246 |              0.018 |
| tranco       |  888 |              0.857 |
| tranco_vn    |  353 |              0.006 |
| tinnhiem_org |  338 |              0.009 |

## Báo nhầm theo đuôi tên miền (test)

| domain_group   |    n |   false_alarm_rate |
|:---------------|-----:|-------------------:|
| gov/edu .vn    | 2466 |              0     |
| không phải .vn |  927 |              0.865 |
| .vn khác       |  432 |              0.009 |

## 20 link lừa đảo bị bỏ sót (validation, để phân tích lỗi)

- `accfreefire.vn`
- `acclienquan24h.vn`
- `atmonline.vn`
- `autord.vn`
- `bc.game`
- `biekhofen.de`
- `bifa.im`
- `blackspy.vn`
- `bnc.vip`
- `cashspace.vn`
- `chongscam.tk`
- `clmm.ae`
- `clmm.at`
- `clmm.gs`
- `cltx.tv`
- `credy.vn`
- `daugiailmht2022.vn`
- `dr-graudenz.de`
- `ed-skorpion.de`
- `flowtrader.com.vn`

## 20 link bình thường bị báo nhầm (validation)

- `mail.vietnam.travel`
- `vietnam.travel`
- `trungtamytebadinh.com`
- `vietnamworks.com`
- `thietbidientranle.com`
- `benhvien198.net`
- `cedcnhatrang.net`
- `bvnhithanhhoa.com`
- `benhviennoitietthanhhoa.com`
- `kemducphat.com`
- `nhakhoathanhtam.com`
- `dhdlogistics.com`
- `intemchonghanggia.com`
- `thietbiytegialinh.com`
- `phukiensongtoan.com`
- `dulichdalat.pro`
- `lideehaus.com`
- `dichvuchuyenphatnhanhquoctegiare.com`
- `adelacruises.com`
- `duoctinphong.com`
