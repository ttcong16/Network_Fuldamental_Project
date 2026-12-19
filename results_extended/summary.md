# Kết quả M/M/c/∞ và D/M/c/∞ trên ns-3

- ns-3 3.41: **74 cấu hình**, **370 lần chạy**.
- Đúng **100,000 yêu cầu được đo/lần chạy** sau warmup.
- Tổng được đo: **37,000,000**; kể cả khởi động: **38,850,000**.
- UDP gửi/nhận: **38,850,000/38,850,000**.
- Trễ mạng lớn nhất: **2.492 µs**.
- Bảo toàn yêu cầu, hoàn tất đủ mẫu, seed và tổng hợp mean/std/SE/CI từ dữ liệu gốc: đạt.

## Kiểm chứng M/M/c bằng Erlang C

Giá trị lý thuyết trong CI từng điểm 95%: **135/148**.

| Chỉ tiêu | Sai số tương đối trung bình |
|---|---:|
| Xác suất chờ | 0.984% |
| Số yêu cầu chờ | 2.751% |
| Thời gian chờ | 2.724% |
| Thời gian trong hệ thống | 0.570% |

## So sánh hai nguồn ở cùng λ, μ, c

Erlang C chỉ kiểm chứng M/M/c. D/M/c được đánh giá thực nghiệm, không coi Erlang C là lý thuyết của D/M/c.

| Thí nghiệm | ρ | c | Tq M/M/c (s) | Tq D/M/c (s) | Giảm theo trung bình mẫu |
|---|---:|---:|---:|---:|---:|
| load_sweep | 0.20 | 2 | 0.062919 | 0.000463 | 99.26% |
| load_sweep | 0.40 | 2 | 0.286071 | 0.033503 | 88.29% |
| load_sweep | 0.50 | 2 | 0.500720 | 0.097442 | 80.54% |
| load_sweep | 0.60 | 2 | 0.845623 | 0.235111 | 72.20% |
| load_sweep | 0.75 | 2 | 1.916843 | 0.745367 | 61.11% |
| load_sweep | 0.80 | 2 | 2.698825 | 1.085921 | 59.76% |
| load_sweep | 0.90 | 2 | 6.370292 | 2.960370 | 53.53% |
| load_sweep | 0.95 | 2 | 14.284373 | 6.635678 | 53.55% |
| load_sweep | 0.20 | 4 | 0.004552 | 0.000002 | 99.97% |
| load_sweep | 0.40 | 4 | 0.057006 | 0.003128 | 94.51% |
| load_sweep | 0.50 | 4 | 0.133814 | 0.016214 | 87.88% |
| load_sweep | 0.60 | 4 | 0.274160 | 0.054725 | 80.04% |
| load_sweep | 0.75 | 4 | 0.749853 | 0.243516 | 67.52% |
| load_sweep | 0.80 | 4 | 1.070702 | 0.402405 | 62.42% |
| load_sweep | 0.90 | 4 | 3.017973 | 1.325044 | 56.09% |
| load_sweep | 0.95 | 4 | 6.501407 | 3.124319 | 51.94% |
| load_sweep | 0.20 | 6 | 0.000523 | 0.000000 | 100.00% |
| load_sweep | 0.40 | 6 | 0.016893 | 0.000344 | 97.97% |
| load_sweep | 0.50 | 6 | 0.050259 | 0.003580 | 92.88% |
| load_sweep | 0.60 | 6 | 0.128381 | 0.018374 | 85.69% |
| load_sweep | 0.75 | 6 | 0.430986 | 0.121974 | 71.70% |
| load_sweep | 0.80 | 6 | 0.668350 | 0.218685 | 67.28% |
| load_sweep | 0.90 | 6 | 1.792675 | 0.760532 | 57.58% |
| load_sweep | 0.95 | 6 | 4.457997 | 1.937801 | 56.53% |
| load_sweep | 0.20 | 8 | 0.000044 | 0.000000 | 100.00% |
| load_sweep | 0.40 | 8 | 0.006007 | 0.000058 | 99.03% |
| load_sweep | 0.50 | 8 | 0.022230 | 0.000906 | 95.92% |
| load_sweep | 0.60 | 8 | 0.065005 | 0.007249 | 88.85% |
| load_sweep | 0.75 | 8 | 0.269578 | 0.070826 | 73.73% |
| load_sweep | 0.80 | 8 | 0.429982 | 0.132799 | 69.12% |
| load_sweep | 0.90 | 8 | 1.351800 | 0.532664 | 60.60% |
| load_sweep | 0.95 | 8 | 3.147306 | 1.408500 | 55.25% |
| server_sweep | 0.75 | 4 | 0.777763 | 0.249055 | 67.98% |
| server_sweep | 0.60 | 5 | 0.174512 | 0.030283 | 82.65% |
| server_sweep | 0.50 | 6 | 0.050073 | 0.003698 | 92.61% |
| server_sweep | 0.43 | 7 | 0.014785 | 0.000340 | 97.70% |
| server_sweep | 0.38 | 8 | 0.003770 | 0.000026 | 99.32% |

Điểm D/M/c ít lượt chờ nhất: **load_c6_r200_constant**, quan sát **0/500,000** yêu cầu phải chờ. Khi số lượt chờ rất ít, ước lượng độ trễ/xác suất chờ và CI kém chắc chắn; không diễn giải phần trăm giảm ở điểm này như một kết luận chính xác.

## Cách diễn giải

- CI Student-t 95% dùng các lần chạy độc lập làm mẫu; đây là CI từng điểm, không phải bảo đảm đồng thời cho mọi điểm.
- Phần trăm giảm là so sánh trung bình mẫu, không phải một kiểm định về mức giảm.
- Ở tải thấp, rất ít hoặc không quan sát được yêu cầu chờ trong D/M/c; trung bình/CI bằng 0 không chứng minh xác suất chờ thực sự bằng 0.
- Các độ trễ được đo từ lúc ứng dụng server nhận gói, không cộng độ trễ mạng. Trung bình số yêu cầu chờ được tích phân theo thời gian, không suy ra từ công thức Little.
- Khi thay đổi nguồn đến, số yêu cầu trong hệ thống của D/M/c không còn tự nó là quá trình birth–death Markov như M/M/c lý tưởng.

Xem [lý thuyết M/M/c](analytical/MMc.csv), [mô phỏng M/M/c](simulation/MMc.csv), [mô phỏng D/M/c](simulation/DMc.csv) và [từng lần chạy](raw/replications.csv).
