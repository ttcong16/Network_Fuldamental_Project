# Kết quả M/M/c/∞ và D/M/c/∞ trên ns-3

- ns-3 3.41: **20 cấu hình**, **100 lần chạy**.
- Đúng **100,000 yêu cầu được đo/lần chạy** sau warmup.
- Tổng được đo: **10,000,000**; kể cả khởi động: **10,500,000**.
- UDP gửi/nhận: **10,500,000/10,500,000**.
- Trễ mạng lớn nhất: **2.339 µs**.
- Bảo toàn yêu cầu, hoàn tất đủ mẫu, seed và tổng hợp mean/std/SE/CI từ dữ liệu gốc: đạt.

## Kiểm chứng M/M/c bằng Erlang C

Giá trị lý thuyết trong CI từng điểm 95%: **34/40**.

| Chỉ tiêu | Sai số tương đối trung bình |
|---|---:|
| Xác suất chờ | 0.554% |
| Số yêu cầu chờ | 2.282% |
| Thời gian chờ | 2.216% |
| Thời gian trong hệ thống | 0.495% |

## So sánh hai nguồn ở cùng λ, μ, c

Erlang C chỉ kiểm chứng M/M/c. D/M/c được đánh giá thực nghiệm, không coi Erlang C là lý thuyết của D/M/c.

| Thí nghiệm | ρ | c | Tq M/M/c (s) | Tq D/M/c (s) | Giảm theo trung bình mẫu |
|---|---:|---:|---:|---:|---:|
| load_sweep | 0.20 | 4 | 0.004552 | 0.000002 | 99.97% |
| load_sweep | 0.40 | 4 | 0.057006 | 0.003128 | 94.51% |
| load_sweep | 0.60 | 4 | 0.274160 | 0.054725 | 80.04% |
| load_sweep | 0.80 | 4 | 1.070702 | 0.402405 | 62.42% |
| load_sweep | 0.90 | 4 | 3.017973 | 1.325044 | 56.09% |
| server_sweep | 0.75 | 4 | 0.777763 | 0.249055 | 67.98% |
| server_sweep | 0.60 | 5 | 0.174512 | 0.030283 | 82.65% |
| server_sweep | 0.50 | 6 | 0.050073 | 0.003698 | 92.61% |
| server_sweep | 0.43 | 7 | 0.014785 | 0.000340 | 97.70% |
| server_sweep | 0.38 | 8 | 0.003770 | 0.000026 | 99.32% |

Điểm D/M/c ít lượt chờ nhất: **load_c4_r200_constant**, quan sát **1/500,000** yêu cầu phải chờ. Khi số lượt chờ rất ít, ước lượng độ trễ/xác suất chờ và CI kém chắc chắn; không diễn giải phần trăm giảm ở điểm này như một kết luận chính xác.

## Cách diễn giải

- CI Student-t 95% dùng các lần chạy độc lập làm mẫu; đây là CI từng điểm, không phải bảo đảm đồng thời cho mọi điểm.
- Phần trăm giảm là so sánh trung bình mẫu, không phải một kiểm định về mức giảm.
- Ở tải thấp, rất ít hoặc không quan sát được yêu cầu chờ trong D/M/c; trung bình/CI bằng 0 không chứng minh xác suất chờ thực sự bằng 0.
- Các độ trễ được đo từ lúc ứng dụng server nhận gói, không cộng độ trễ mạng. Trung bình số yêu cầu chờ được tích phân theo thời gian, không suy ra từ công thức Little.
- Khi thay đổi nguồn đến, số yêu cầu trong hệ thống của D/M/c không còn tự nó là quá trình birth–death Markov như M/M/c lý tưởng.

Xem [lý thuyết M/M/c](analytical/MMc.csv), [mô phỏng M/M/c](simulation/MMc.csv), [mô phỏng D/M/c](simulation/DMc.csv) và [từng lần chạy](raw/replications.csv).
