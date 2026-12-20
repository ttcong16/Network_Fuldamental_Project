# Kết quả M/M/c/∞ và D/M/c/∞ trên ns-3

- ns-3 3.41: **90 cấu hình**, **450 lần chạy**.
- Đúng **100,000 yêu cầu được đo/lần chạy** sau warmup.
- Tổng được đo: **45,000,000**; kể cả khởi động: **47,250,000**.
- UDP gửi/nhận: **47,250,000/47,250,000**.
- Trễ mạng lớn nhất: **2.492 µs**.
- Bảo toàn yêu cầu, hoàn tất đủ mẫu, seed và tổng hợp mean/std/SE/CI từ dữ liệu gốc: đạt.

## Kiểm chứng hai mô hình bằng lý thuyết

- **M/M/c**: Erlang C (Chương 3, slide 44–50).
- **D/M/c**: xích Markov nhúng tại các thời điểm đến của hàng GI/M/c (Kulkarni, mục 7.6.2). Giữa hai lượt đến, hệ chỉ có rời đi với tốc độ min(n, c)μ. σ là nghiệm trong (0, 1) của σ = e^{−(1−σ)/ρ}.

| | M/M/c | D/M/c |
|---|---:|---:|
| Giá trị lý thuyết nằm trong KTC 95% từng điểm | 167/180 | 156/180 |
| Cấu hình có ≥ 100 lượt chờ trong 5 lần chạy | 45/45 | 41/45 |

Sai số tương đối trung bình giữa trung bình mô phỏng và lý thuyết:

| Chỉ tiêu | M/M/c, mọi điểm | M/M/c, ≥ 100 lượt chờ | D/M/c, mọi điểm | D/M/c, ≥ 100 lượt chờ |
|---|---:|---:|---:|---:|
| Xác suất chờ | 0.846% | 0.846% | 7.404% | 1.336% |
| Số yêu cầu chờ | 2.527% | 2.527% | 7.503% | 2.328% |
| Thời gian chờ | 2.499% | 2.499% | 7.502% | 2.328% |
| Thời gian trong hệ thống | 0.683% | 0.683% | 0.510% | 0.539% |

Điểm có < 100 lượt chờ: `load_c4_r200_constant`, `load_c6_r200_constant`, `load_c8_r200_constant`, `servers_c8_constant`. Ở đó lý thuyết gần 0 nên một vài lượt chờ đã làm sai số tương đối rất lớn.
Điểm không quan sát được lượt chờ nào có KTC suy biến [0, 0], nên không thể chứa giá trị lý thuyết dương: `load_c6_r200_constant`, `load_c8_r200_constant`.

## Đối chiếu D/M/1 với công thức đóng của Kulkarni

Với c = 1, Định lý 7.15–7.17 cho P(chờ) = σ và Tq = σ/(μ(1−σ)). Bảng dùng trung bình mô phỏng và KTC 95%.

| ρ | σ = P(chờ) lý thuyết | P(chờ) ns-3 | Tq lý thuyết (s) | Tq ns-3 (s) | KTC 95% Tq (s) |
|---:|---:|---:|---:|---:|---|
| 0.20 | 0.006977 | 0.006966 | 0.010539 | 0.010398 | [0.009481, 0.011314] |
| 0.40 | 0.107355 | 0.108874 | 0.180400 | 0.184090 | [0.176696, 0.191483] |
| 0.50 | 0.203188 | 0.203134 | 0.382501 | 0.382067 | [0.373747, 0.390388] |
| 0.60 | 0.324243 | 0.323200 | 0.719734 | 0.721961 | [0.708878, 0.735045] |
| 0.75 | 0.545605 | 0.545644 | 1.801093 | 1.801682 | [1.745263, 1.858100] |
| 0.80 | 0.628630 | 0.625884 | 2.539096 | 2.489847 | [2.380153, 2.599542] |
| 0.90 | 0.806900 | 0.806888 | 6.267989 | 6.290560 | [5.518021, 7.063100] |
| 0.95 | 0.901695 | 0.899934 | 13.758651 | 13.063685 | [11.385557, 14.741813] |

## So sánh hai nguồn ở cùng λ, μ, c

| Thí nghiệm | ρ | c | Tq M/M/c ns-3 (s) | Tq D/M/c ns-3 (s) | Tq D/M/c lý thuyết (s) | Giảm theo mô phỏng | Giảm theo lý thuyết |
|---|---:|---:|---:|---:|---:|---:|---:|
| load_sweep | 0.20 | 1 | 0.373688 | 0.010398 | 0.010539 | 97.22% | 97.19% |
| load_sweep | 0.40 | 1 | 0.988946 | 0.184090 | 0.180400 | 81.39% | 81.96% |
| load_sweep | 0.50 | 1 | 1.497967 | 0.382067 | 0.382501 | 74.49% | 74.50% |
| load_sweep | 0.60 | 1 | 2.243668 | 0.721961 | 0.719734 | 67.82% | 68.01% |
| load_sweep | 0.75 | 1 | 4.526443 | 1.801682 | 1.801093 | 60.20% | 59.98% |
| load_sweep | 0.80 | 1 | 6.086480 | 2.489847 | 2.539096 | 59.09% | 57.68% |
| load_sweep | 0.90 | 1 | 14.359862 | 6.290560 | 6.267989 | 56.19% | 53.57% |
| load_sweep | 0.95 | 1 | 28.897864 | 13.063685 | 13.758651 | 54.79% | 51.72% |
| load_sweep | 0.20 | 2 | 0.062919 | 0.000463 | 0.000468 | 99.26% | 99.25% |
| load_sweep | 0.40 | 2 | 0.286071 | 0.033503 | 0.033481 | 88.29% | 88.28% |
| load_sweep | 0.50 | 2 | 0.500720 | 0.097442 | 0.097371 | 80.54% | 80.53% |
| load_sweep | 0.60 | 2 | 0.845623 | 0.235111 | 0.227966 | 72.20% | 72.98% |
| load_sweep | 0.75 | 2 | 1.916843 | 0.745367 | 0.714503 | 61.11% | 62.95% |
| load_sweep | 0.80 | 2 | 2.698825 | 1.085921 | 1.066672 | 59.76% | 60.00% |
| load_sweep | 0.90 | 2 | 6.370292 | 2.960370 | 2.899483 | 53.53% | 54.66% |
| load_sweep | 0.95 | 2 | 14.284373 | 6.635678 | 6.630011 | 53.55% | 52.25% |
| load_sweep | 0.20 | 4 | 0.004552 | 0.000002 | 0.000002 | 99.97% | 99.95% |
| load_sweep | 0.40 | 4 | 0.057006 | 0.003128 | 0.002889 | 94.51% | 94.90% |
| load_sweep | 0.50 | 4 | 0.133814 | 0.016214 | 0.015435 | 87.88% | 88.17% |
| load_sweep | 0.60 | 4 | 0.274160 | 0.054725 | 0.053991 | 80.04% | 79.94% |
| load_sweep | 0.75 | 4 | 0.749853 | 0.243516 | 0.249427 | 67.52% | 67.36% |
| load_sweep | 0.80 | 4 | 1.070702 | 0.402405 | 0.408756 | 62.42% | 63.45% |
| load_sweep | 0.90 | 4 | 3.017973 | 1.325044 | 1.291767 | 56.09% | 56.27% |
| load_sweep | 0.95 | 4 | 6.501407 | 3.124319 | 3.140685 | 51.94% | 53.02% |
| load_sweep | 0.20 | 6 | 0.000523 | 0.000000 | 0.000000 | 100.00% | 100.00% |
| load_sweep | 0.40 | 6 | 0.016893 | 0.000344 | 0.000374 | 97.97% | 97.75% |
| load_sweep | 0.50 | 6 | 0.050259 | 0.003580 | 0.003641 | 92.88% | 92.66% |
| load_sweep | 0.60 | 6 | 0.128381 | 0.018374 | 0.018720 | 85.69% | 84.76% |
| load_sweep | 0.75 | 6 | 0.430986 | 0.121974 | 0.123303 | 71.70% | 70.76% |
| load_sweep | 0.80 | 6 | 0.668350 | 0.218685 | 0.219132 | 67.28% | 66.14% |
| load_sweep | 0.90 | 6 | 1.792675 | 0.760532 | 0.785663 | 57.58% | 57.54% |
| load_sweep | 0.95 | 6 | 4.457997 | 1.937801 | 2.006905 | 56.53% | 53.63% |
| load_sweep | 0.20 | 8 | 0.000044 | 0.000000 | 0.000000 | 100.00% | 100.00% |
| load_sweep | 0.40 | 8 | 0.006007 | 0.000058 | 0.000058 | 99.03% | 99.01% |
| load_sweep | 0.50 | 8 | 0.022230 | 0.000906 | 0.001017 | 95.92% | 95.41% |
| load_sweep | 0.60 | 8 | 0.065005 | 0.007249 | 0.007645 | 88.85% | 88.31% |
| load_sweep | 0.75 | 8 | 0.269578 | 0.070826 | 0.070739 | 73.73% | 73.58% |
| load_sweep | 0.80 | 8 | 0.429982 | 0.132799 | 0.135514 | 69.12% | 68.41% |
| load_sweep | 0.90 | 8 | 1.351800 | 0.532664 | 0.544304 | 60.60% | 58.62% |
| load_sweep | 0.95 | 8 | 3.147306 | 1.408500 | 1.451608 | 55.25% | 54.14% |
| server_sweep | 0.75 | 4 | 0.777763 | 0.249055 | 0.249427 | 67.98% | 67.36% |
| server_sweep | 0.60 | 5 | 0.174512 | 0.030283 | 0.030915 | 82.65% | 82.55% |
| server_sweep | 0.50 | 6 | 0.050073 | 0.003698 | 0.003641 | 92.61% | 92.66% |
| server_sweep | 0.43 | 7 | 0.014785 | 0.000340 | 0.000335 | 97.70% | 97.63% |
| server_sweep | 0.38 | 8 | 0.003770 | 0.000026 | 0.000023 | 99.32% | 99.42% |

Điểm D/M/c ít lượt chờ nhất: **load_c6_r200_constant**, quan sát **0/500,000** yêu cầu phải chờ. Khi số lượt chờ rất ít, ước lượng độ trễ/xác suất chờ và CI kém chắc chắn; dùng cột lý thuyết để đọc mức giảm ở các điểm này.

## Cách diễn giải

- CI Student-t 95% dùng các lần chạy độc lập làm mẫu; đây là CI từng điểm, không phải bảo đảm đồng thời cho mọi điểm.
- Cột “Giảm theo mô phỏng” so sánh trung bình mẫu; cột “Giảm theo lý thuyết” so Erlang C với lý thuyết D/M/c.
- Ở tải thấp, rất ít hoặc không quan sát được yêu cầu chờ trong D/M/c; trung bình/CI bằng 0 không chứng minh xác suất chờ thực sự bằng 0.
- Các độ trễ được đo từ lúc ứng dụng server nhận gói, không cộng độ trễ mạng. Trung bình số yêu cầu chờ được tích phân theo thời gian, không suy ra từ công thức Little.
- Số yêu cầu trong hệ thống của D/M/c không còn là quá trình sinh–tử Markov như M/M/c, nhưng số yêu cầu mà mỗi lượt đến nhìn thấy là một xích Markov rời rạc (Kulkarni, Định lý 7.14). Lý thuyết D/M/c dựa trên xích này.

Xem [lý thuyết M/M/c](analytical/MMc.csv), [lý thuyết D/M/c](analytical/DMc.csv), [mô phỏng M/M/c](simulation/MMc.csv), [mô phỏng D/M/c](simulation/DMc.csv) và [từng lần chạy](raw/replications.csv).
