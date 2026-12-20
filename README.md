# M/M/c/∞ và D/M/c/∞ trên ns-3

**Cùng tốc độ đến và cùng số worker, yêu cầu đến đều sẽ phải chờ bao lâu so với yêu cầu đến ngẫu nhiên?** Project dùng ns-3 để mô phỏng một hàng FIFO chung, kiểm chứng M/M/c bằng Erlang C, rồi đổi nguồn đến sang D/M/c và kiểm chứng bằng lý thuyết GI/M/c (Kulkarni, mục 7.6.2).

## Chạy đồ án

```bash
cd /home/thanhcong/Documents/CSKTM/CSKTM-mmc-queue-2026.1
source .venv/bin/activate
python main.py
```

Lệnh `python main.py` đọc [config.py](config.py) và tự build `mmc-queue.cc` lần đầu hoặc sau khi file C++ thay đổi. Mặc định chương trình chạy đủ 90 cấu hình của hai thí nghiệm và lưu 17 tệp trong `results/`. Trên máy mới, xem [cách cài đặt](#cài-đặt-trên-máy-mới) để chuẩn bị môi trường Python và công cụ build.

## Đổi cấu hình khi báo cáo

Mở [config.py](config.py), chỉnh phần cấu hình rồi lưu.

| Muốn đổi | Biến cần sửa |
|---|---|
| Tốc độ phục vụ μ của mỗi worker, theo yêu cầu/phút | `SERVICE_RATE_PER_MINUTE` |
| Dãy số worker và các mức tải trong thí nghiệm theo c và ρ | `LOAD_SERVER_VALUES`, `RHO_VALUES`. Chương trình tính λ = ρcμ. |
| Tốc độ đến λ theo yêu cầu/phút và dãy số worker trong thí nghiệm tăng worker | `FIXED_ARRIVAL_RATE_PER_MINUTE`, `SERVER_VALUES` |
| Băng thông và độ trễ liên kết | `LINK_DATA_RATE`, `LINK_DELAY` |
| Số lượt khởi động, số mẫu đo, số lần lặp và seed | `DEFAULT_WARMUP`, `DEFAULT_ARRIVALS`, `DEFAULT_REPLICATIONS`, `DEFAULT_SEED` |
| Số lượt chờ tối thiểu để một điểm được tính vào sai số tương đối trung bình | `MIN_WAITS_FOR_RELATIVE_ERROR` |
| Số mẫu khi chạy nhanh và thư mục lưu | `QUICK_WARMUP`, `QUICK_ARRIVALS`, `QUICK_REPLICATIONS`, `QUICK_OUTPUT_DIR` |
| Thư mục lưu khi chạy đầy đủ | `FULL_OUTPUT_DIR` |

Ví dụ, đổi `SERVICE_RATE_PER_MINUTE` từ `40.0` thành `50.0` và đặt `QUICK_RUN = True`. Mỗi cấu hình cần λ < cμ. Lưu file rồi chạy:

```bash
python main.py
```

Với `QUICK_RUN = True`, mỗi lượt đo 1.000 yêu cầu sau 100 lượt khởi động và mỗi cấu hình lặp 3 lần. Kết quả được ghi vào `/tmp/csktm-ns3-demo` trên máy này. Lần chạy nhanh mất khoảng 15 giây. Đặt `QUICK_RUN = False` để chạy đầy đủ lại theo cấu hình trong file, mất khoảng 3 phút. Lần chạy đầy đủ ghi đè `results/`, tức các số liệu trong Report.docx. Muốn khôi phục, trả các giá trị về như cũ rồi chạy lại: seed cố định nên các tệp được tạo lại y hệt. Nếu có điểm vi phạm λ < cμ, chương trình dừng và báo tên điểm cùng biến cần sửa. Khi chỉnh thuật toán trong `mmc-queue.cc`, lưu file C++ rồi chạy cùng lệnh để chương trình tự biên dịch và mô phỏng.

## Trình tự báo cáo

1. Mở [mmc-queue.cc](mmc-queue.cc). Bắt đầu ở `main()` để chỉ ra hai node truyền gói UDP qua liên kết point-to-point. Theo dõi `NextInterval()` → `Receive()` → `StartJob()` → `Complete()`. Khi hết worker rảnh, yêu cầu vào cuối hàng. Worker vừa rảnh sẽ nhận yêu cầu đầu hàng.
2. Mở [main.py](main.py). Dùng `erlang_c()` và `mmc_metrics()` để tính giá trị chuẩn của M/M/c, `decay_rate()` và `arrival_epoch_metrics()` (qua `dmc_metrics()`) để tính giá trị chuẩn của D/M/c. Sau đó trình bày cách `run_simulation_sweep()` chạy từng cấu hình với các lần lặp độc lập.
3. Mở [tóm tắt](results/summary.md), [hình kiểm chứng M/M/c](results/figures/validate_MMc.png), [hình kiểm chứng D/M/c](results/figures/validate_DMc.png) và [hình so sánh hai nguồn](results/figures/compare_models.png). Kiểm chứng từng mô hình với lý thuyết của nó trước khi so sánh ảnh hưởng của nguồn đến.

## Mô hình và công thức

```text
Client ─── UDP 64 byte qua liên kết 1 Gbps, 1 µs ───► Server
                                                     FIFO chung → c worker → hoàn tất
```

Một gói UDP đại diện cho một yêu cầu. Hàng đợi nằm trong ứng dụng server, có sức chứa vô hạn. Mỗi worker là một vị trí phục vụ mô phỏng với thời gian xử lý mũ, trung bình 1/μ, độc lập với kích thước gói. Phạm vi khảo sát là thời gian chờ và hiệu năng phục vụ. Các yếu tố lỗi gói, RR/WRR và định tuyến nằm ngoài thí nghiệm.

| Thuộc tính | M/M/c/∞ | D/M/c/∞ |
|---|---|---|
| Khoảng giữa hai lượt đến | Phân phối mũ, trung bình 1/λ | Cố định 1/λ |
| Phục vụ | c worker giống nhau, mỗi worker có tốc độ μ | Như M/M/c |
| Điều kiện ổn định | ρ = λ/(cμ) < 1 | ρ = λ/(cμ) < 1 |
| Cách đánh giá | So sánh mô phỏng với Erlang C | So sánh mô phỏng với lý thuyết GI/M/c, rồi so với M/M/c ở cùng λ, μ, c |

M/M/c lý tưởng có tốc độ sinh λ và tốc độ chết min(n,c)μ ở trạng thái n. Với D/M/c, cần biết thêm thời gian tới lượt đến kế tiếp để mô tả tiến trình. Vì vậy riêng số yêu cầu trong hệ thống không còn là quá trình sinh–tử Markov như trong M/M/c. Tuy nhiên, số yêu cầu X*ₙ mà lượt đến thứ n nhìn thấy vẫn là một xích Markov rời rạc (Kulkarni, Định lý 7.14). Đây là cơ sở lý thuyết cho D/M/c ở mục dưới.

Theo [Chương 3, slide 44–50](../Lecturer/03-Queueing%20Theory.pdf), đặt a = λ/μ và ρ = a/c. Với M/M/c, ta có

```text
                 a^c / [c! (1-ρ)]
P(chờ) = -------------------------------------
          Σ(n=0..c-1) a^n/n! + a^c/[c!(1-ρ)]

Tq = P(chờ) / (cμ - λ)      Nq = λTq      T = Tq + 1/μ
```

Với D/M/c, theo [Kulkarni, mục 7.6.2](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf), giữa hai lượt đến cách nhau đúng 1/λ hệ chỉ có rời đi với tốc độ min(n,c)μ. Ma trận chuyển P của xích X*ₙ lấy từ exp(Q/λ), trong đó Q là bộ sinh của quá trình chỉ-chết. `arrival_epoch_metrics()` giải πP = π rồi tính

```text
σ ∈ (0,1) thỏa σ = exp(−(1−σ)/ρ)          (Định lý 7.15, với khoảng đến cố định)
P(chờ) = Σ(j≥c) πj      Tq = Σ(j≥c) πj (j−c+1) / (cμ) = P(chờ) / (cμ(1−σ))
Nq = λTq      T = Tq + 1/μ
```

Phần đuôi j ≥ c−1 giảm theo cấp số nhân với tỷ số σ, nên xích được cắt khi σ^m < 10⁻¹⁵. Với c = 1, kết quả trùng công thức đóng P(chờ) = σ và Tq = σ/(μ(1−σ)) (Định lý 7.15–7.17). Nếu thay khoảng đến cố định bằng khoảng đến mũ, cùng hàm này cho lại đúng Erlang C. Hai tính chất này được kiểm tra trong `tests/test_queue.py`.

**Điểm đối chiếu với Bài 3.3, slide 93.** Với c = 4, λ = 120 yêu cầu/phút, μ = 40 yêu cầu/phút/worker, ta có ρ = 0,75. Hệ thống ổn định. Erlang C cho P(chờ) = 50,9434%, Nq = 1,528302, Tq = 0,764151 s và T = 2,264151 s. Nếu đổi sang nguồn đều, lý thuyết D/M/c cho σ = 0,545605, P(chờ) = 30,2236% và Tq = 0,249427 s.

## Hai thí nghiệm

| Thí nghiệm | Giữ cố định | Thay đổi |
|---|---|---|
| Lưới tải và số worker (`load_sweep`) | μ = 40 yêu cầu/phút/worker | c ∈ {1, 2, 4, 6, 8}, ρ ∈ {0,20 / 0,40 / 0,50 / 0,60 / 0,75 / 0,80 / 0,90 / 0,95}, λ = ρcμ |
| Tăng worker (`server_sweep`) | λ = 120/phút, μ = 40/phút/worker | c = 4, 5, 6, 7, 8 |

Lưới tải có 80 cấu hình (5 số worker × 8 mức tải × 2 nguồn). Hàng c = 1 cho phép đối chiếu trực tiếp D/M/1 với công thức đóng của Kulkarni và M/M/1 với bài giảng. Phép quét ở λ cố định có 10 cấu hình (5 số worker × 2 nguồn). Mỗi cấu hình lặp 5 lần và đo 100.000 yêu cầu mỗi lượt, tổng cộng **450 lượt và 45.000.000 yêu cầu đo**. Tính cả 5.000 yêu cầu khởi động mỗi lượt, tổng cộng có 47.250.000 gói UDP. Seed của mỗi lượt được suy ra từ tên cấu hình, nên khi thêm cấu hình mới, các cấu hình cũ vẫn cho đúng số liệu cũ. Python đổi tốc độ từ phút sang giây trước khi gọi C++.

- [Lưới tải và số worker](results/figures/compare_models.png) hiển thị thời gian chờ của hai nguồn và chênh lệch về thời gian chờ, xác suất chờ. Khi so các giá trị c tại cùng ρ, λ thay đổi theo λ = ρcμ.
- [Đồ thị tăng worker](results/figures/worker_sweep.png) trình bày tám chỉ tiêu khi thêm worker tại cùng λ = 120 yêu cầu/phút, kèm đường lý thuyết của cả hai nguồn.

### Cách đo

- Mỗi lần chạy bắt đầu với hàng rỗng. Sau khởi động, server giữ trạng thái hàng, đo đúng nhóm yêu cầu tiếp theo rồi xử lý hết phần còn lại sau khi nguồn dừng.
- P(chờ) là tỷ lệ yêu cầu phải vào hàng. Tq tính từ lúc server nhận gói tới lúc bắt đầu phục vụ. T tính tới lúc hoàn tất. Độ trễ mạng được đo riêng. Liên kết nhanh giúp hạn chế sai lệch khoảng đến do tuần tự hóa gói.
- `Integrate()` tích phân số yêu cầu trong hàng và số worker bận theo thời gian. Cửa sổ đo Nq, số yêu cầu trong hệ thống, mức sử dụng và thông lượng bắt đầu ngay sau lượt khởi động cuối, kết thúc khi yêu cầu đo cuối cùng đến. Khi khởi động bằng 0, cửa sổ bắt đầu ở giây 0. Quan hệ Little có sai lệch biên trên cửa sổ hữu hạn.
- Thời lượng đo của nguồn Poisson là ngẫu nhiên. Với nguồn đều, thời lượng xấp xỉ n/λ do ns-3 làm tròn thời gian đến nanosecond. Khoảng đến dùng stream 0, thời gian phục vụ dùng stream 1. Seed gốc và số run xác định lần chạy để có thể tái lập.
- Khoảng tin cậy Student-t 95% tại từng điểm là `mean ± t(0,975, reps−1) × std / √reps`. Mỗi lần lặp độc lập đóng góp một mẫu. Các yêu cầu liên tiếp trong cùng lần chạy có thể tương quan.

## Kết quả mặc định

Cả 47.250.000 gói đều tới server. Trễ mạng lớn nhất quan sát được là 2,492 µs. Lý thuyết nằm trong khoảng tin cậy 95% tương ứng ở **167/180 giá trị của M/M/c** và **156/180 giá trị của D/M/c**. Đây là thống kê mô tả cho các chỉ tiêu có tương quan, với 5 lần lặp mỗi cấu hình. Các giá trị lệch có cả dấu dương và âm, nên không có sai lệch một chiều. Hai điểm D/M/c ở ρ = 0,20 với c = 6 và c = 8 không có lượt chờ nào, nên KTC co về [0, 0] và không thể chứa giá trị lý thuyết dương.

| Sai số tương đối trung bình so với lý thuyết | P(chờ) | Nq | Tq | T |
|---|---:|---:|---:|---:|
| M/M/c so với Erlang C, 45 cấu hình | 0,846% | 2,527% | 2,499% | 0,683% |
| D/M/c so với GI/M/c, 41 cấu hình có ≥ 100 lượt chờ | 1,336% | 2,328% | 2,328% | 0,539% |
| D/M/c so với GI/M/c, cả 45 cấu hình | 7,404% | 7,503% | 7,502% | 0,510% |

Ở bốn cấu hình D/M/c có dưới 100 lượt chờ trong 500.000 yêu cầu đo, lý thuyết gần 0. Khi đó chỉ cần vài lượt chờ đã làm sai số tương đối rất lớn, nên dòng cuối cao hơn. [summary.md](results/summary.md) liệt kê các điểm này và bảng D/M/1 so với công thức đóng. Ở đó Tq lý thuyết nằm trong KTC 95% tại cả 8 mức tải.

| Cấu hình | Tq M/M/c ns-3 (s) | Tq D/M/c ns-3 (s) | Tq D/M/c lý thuyết (s) | Giảm theo mô phỏng | Giảm theo lý thuyết |
|---|---:|---:|---:|---:|---:|
| c = 1, ρ = 0,90 | 14,359862 | 6,290560 | 6,267989 | 56,19% | 53,57% |
| c = 4, ρ = 0,80 | 1,070702 | 0,402405 | 0,408756 | 62,42% | 63,45% |
| c = 4, ρ = 0,90 | 3,017973 | 1,325044 | 1,291767 | 56,09% | 56,27% |
| c = 4, ρ = 0,95 | 6,501407 | 3,124319 | 3,140685 | 51,94% | 53,02% |
| λ = 120/phút, c = 4 | 0,777763 | 0,249055 | 0,249427 | 67,98% | 67,36% |
| λ = 120/phút, c = 6 | 0,050073 | 0,003698 | 0,003641 | 92,61% | 92,66% |

Trong các cấu hình đã thử, thời gian chờ tăng theo tải và giảm khi thêm worker ở cùng λ. Nguồn đều có thời gian chờ trung bình thấp hơn, và lý thuyết cho cùng kết luận. Cột lý thuyết so Erlang C với lý thuyết D/M/c nên không chịu nhiễu mẫu. Đây là phiên bản phía nguồn đến của nhận xét ở [Chương 3, slide 64 và 67](../Lecturer/03-Queueing%20Theory.pdf): trong các M/G/1 cùng tải, M/D/1 có thời gian chờ nhỏ nhất. Tại D/M/c, c = 4 và ρ = 0,20, chỉ 1/500.000 yêu cầu phải chờ nên ước lượng ở điểm này còn nhiều bất định. Nếu mẫu có 0 lượt chờ, xác suất chờ thực vẫn có thể dương.

![Kiểm chứng M/M/c](results/figures/validate_MMc.png)

![Kiểm chứng D/M/c](results/figures/validate_DMc.png)

![So sánh hai nguồn theo tải và số worker](results/figures/compare_models.png)

## Chạy từng phần và kiểm tra bằng lệnh tùy chọn

```bash
.venv/bin/python main.py --n 100000 --warmup 5000 --reps 5 --seed 2026
.venv/bin/python main.py --only analytical
.venv/bin/python main.py --only sim
.venv/bin/python main.py --only validate
.venv/bin/python main.py --only plot
.venv/bin/python main.py --skip-sim
.venv/bin/python -m unittest discover -s tests -v
```

`--skip-sim` dùng lại các số đo đã lưu để tính lý thuyết, đối chiếu và vẽ hình. `--only analytical` cập nhật `analytical/MMc.csv` và `analytical/DMc.csv`. `--only sim` cập nhật bảng theo mô hình và dữ liệu từng lượt. Dùng `--only validate` và `--only plot` để cập nhật báo cáo và hình sau khi chạy riêng phần mô phỏng. Sau khi đổi cấu hình, chạy lại toàn bộ bằng `main.py`. Nếu đổi lưới cấu hình mà chỉ chạy `--skip-sim`, chương trình báo `Missing configurations` thay vì ghi lý thuyết lệch với số đo cũ. Báo cáo tự động ghi số mẫu thực chạy. Các số ở mục kết quả trên là của lần chạy mặc định.

| Mã hỗ trợ | Chức năng |
|---|---|
| [config.py](config.py) | Các thông số để chỉnh khi chạy thí nghiệm |
| [lab/experiment.py](lab/experiment.py) | Tạo cấu hình, gọi C++, đọc và ghi CSV, tính trung bình và CI |
| [lab/report.py](lab/report.py) | Kiểm tra dữ liệu, đối chiếu Erlang C, so sánh hai nguồn và xuất báo cáo |
| [visualize.py](visualize.py) | Vẽ hình lý thuyết, mô phỏng, kiểm chứng, so sánh và tạo demo NetAnim |
| [lab/build.py](lab/build.py) | Dựng ns-3 và NetAnim |
| [tests/test_queue.py](tests/test_queue.py) | Kiểm tra Erlang C, lý thuyết D/M/c (công thức đóng D/M/1, quy về Erlang C), FIFO, phục vụ song song, trace, số đếm và khả năng tái lập |

### Cấu trúc thư mục kết quả

| File | Cách sử dụng |
|---|---|
| [summary.md](results/summary.md) | Xem sai số, số lượt chờ và so sánh hai nguồn |
| [analytical/MMc.csv](results/analytical/MMc.csv) và [analytical/DMc.csv](results/analytical/DMc.csv) | Giá trị lý thuyết: Erlang C cho M/M/c, xích GI/M/c (kèm cột `sigma`) cho D/M/c |
| [simulation/MMc.csv](results/simulation/MMc.csv) và [simulation/DMc.csv](results/simulation/DMc.csv) | Trung bình và KTC 95% của từng nguồn |
| [analytical_MMc.png](results/figures/analytical_MMc.png) và [analytical_DMc.png](results/figures/analytical_DMc.png) | Hình lý thuyết của từng mô hình theo mức tải |
| [simulation_MMc.png](results/figures/simulation_MMc.png) và [simulation_DMc.png](results/figures/simulation_DMc.png) | Hai hình mô phỏng theo mức tải |
| [validate_MMc.png](results/figures/validate_MMc.png), [validate_DMc.png](results/figures/validate_DMc.png) và [compare_models.png](results/figures/compare_models.png) | Kiểm chứng từng mô hình với lý thuyết và đối chiếu hai nguồn |
| [worker_sweep.png](results/figures/worker_sweep.png) | Tám chỉ tiêu khi thay đổi số worker tại λ cố định |
| [animation/poisson.xml](results/animation/poisson.xml) và [animation/constant.xml](results/animation/constant.xml) | Mở trong NetAnim để xem hai nguồn đến |
| [raw/replications.csv](results/raw/replications.csv) và [raw/run_info.json](results/raw/run_info.json) | Kiểm tra từng lần lặp, cấu hình, phiên bản, hash mã C++, tổng số mẫu và kết quả kiểm chứng |

Mỗi CSV có một dòng cho mỗi cấu hình của mô hình. Dùng cột `experiment` để chọn `load_sweep` hoặc `server_sweep`. Ví dụ, `avg_wait_s` là thời gian chờ trung bình, còn `avg_wait_s_ci95_low` và `avg_wait_s_ci95_high` là hai cận KTC trong bảng mô phỏng.

Chương trình ghép các bảng theo cấu hình để tính sai số so với lý thuyết của từng nguồn, kiểm tra KTC và so sánh hai nguồn trong `summary.md`.

Khi kiểm tra, `network_sent == network_received`, `arrivals == cohort_completed` và `flow_residual == 0`. Chương trình đối chiếu cấu hình, loại nguồn và seed, sau đó tính lại mean, std, SE và CI từ các lần chạy.

### Tham số C++ và demo NetAnim

```bash
.deps/ns-3.41/ns3 run "mmc-queue --arrivalModel=poisson --servers=4 --lambda=2 --mu=0.6666666666666666 --warmup=5000 --arrivals=100000 --baseSeed=2026 --run=1"
.venv/bin/python visualize.py --arrival-model poisson
.venv/bin/python visualize.py --arrival-model constant
```

Thêm `--traceFile=jobs.csv --queueTrace=queue.csv` vào chuỗi tham số C++ để lưu từng yêu cầu và trạng thái hàng đợi, hoặc `--pcapPrefix=demo` để xem gói bằng Wireshark. Trace gồm cả khởi động và phần xử lý sau khi nguồn dừng. `RecordState()` chỉ ghi lại trạng thái.

Demo mặc định dùng c = 4, ρ = 0,90, 200 yêu cầu và 0 lượt khởi động. Có thể chỉnh `--servers`, `--rho`, `--arrivals`, `--run` và `--no-open`. Do λ = ρcμ, đổi c ở cùng ρ cũng đổi λ. Mỗi lần chạy `visualize.py` chỉ cập nhật XML của nguồn được chọn trong `results/animation/`. Thêm `--no-open` để tạo XML rồi thoát.

Trong NetAnim, mở XML rồi bấm Play hoặc Step. Nhãn `FIFO` là số yêu cầu đang chờ và `Busy` là số worker đang bận. Vào **Stats → Counter Tables** để xem các bộ đếm. Demo phát lại trace ngắn để minh họa, còn số liệu báo cáo lấy từ thí nghiệm đầy đủ.

## Cài đặt trên máy mới

Dùng Ubuntu, Python ≥ 3.12, g++, make và CMake. Chạy các lệnh sau tại thư mục project.

```bash
sudo apt install build-essential cmake python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

`--build` chuẩn bị ns-3.41 trong `.deps/ns-3.41` và liên kết `scratch/mmc-queue.cc` tới file nguồn ở thư mục chính. Sau khi sửa C++, lệnh chạy mô phỏng sẽ build lại khi cần. Có thể dùng trực tiếp `.deps/ns-3.41/ns3 build mmc-queue` sau lần thiết lập đầu tiên.

Để cài thêm giao diện xem lại demo, chạy `python main.py --build-netanim`. Lệnh này dựng NetAnim 3.109 cho Ubuntu 24.04, dùng Qt runtime của máy và tải các file phát triển Qt cục bộ khi thiếu qmake. Mục “CSKTM M-M-c - NetAnim” trong danh sách ứng dụng mở demo Poisson. [requirements-lock.txt](requirements-lock.txt) ghi phiên bản thư viện Python của môi trường bàn giao.

Project vận dụng cách khởi động, lặp và đối chiếu từ `mm1.py`, cách ghi trace và CSV từ `network_lab.cc`, cùng cách lập lịch sự kiện từ `window_lab.cc` trong [lab_materials](../lab_materials/). Mẫu mạng ghi ns-3.47. Project sử dụng ns-3.41.
