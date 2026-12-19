# M/M/c/∞ và D/M/c/∞ trên ns-3

**Cùng tốc độ đến và cùng số worker, yêu cầu đến đều sẽ phải chờ bao lâu so với yêu cầu đến ngẫu nhiên?** Project dùng ns-3 để mô phỏng một hàng FIFO chung, kiểm chứng M/M/c bằng Erlang C rồi đổi nguồn đến sang D/M/c.

## Chạy đồ án

```bash
cd /home/thanhcong/Documents/CSKTM/CSKTM-mmc-queue-2026.1
source .venv/bin/activate
python main.py
```

Lệnh `python main.py` đọc [config.py](config.py) và tự build `mmc-queue.cc` lần đầu hoặc sau khi file C++ thay đổi. Chương trình chạy cả hai nguồn và cập nhật các thư mục `results/analytical/`, `results/simulation/` và `results/figures/`. Trên máy mới, xem [cách cài đặt](#cài-đặt-trên-máy-mới) để chuẩn bị môi trường Python và công cụ build.

## Đổi cấu hình khi báo cáo

Mở [config.py](config.py), chỉnh phần cấu hình rồi lưu.

| Muốn đổi | Biến cần sửa |
|---|---|
| Tốc độ phục vụ μ của mỗi worker, theo yêu cầu/phút | `SERVICE_RATE_PER_MINUTE` |
| Số worker và các mức tải trong thí nghiệm tăng tải | `LOAD_SERVERS`, `RHO_VALUES`. Chương trình tính λ = ρcμ. |
| Tốc độ đến λ theo yêu cầu/phút và dãy số worker trong thí nghiệm tăng worker | `FIXED_ARRIVAL_RATE_PER_MINUTE`, `SERVER_VALUES` |
| Băng thông và độ trễ liên kết | `LINK_DATA_RATE`, `LINK_DELAY` |
| Số lượt khởi động, số mẫu đo, số lần lặp và seed | `DEFAULT_WARMUP`, `DEFAULT_ARRIVALS`, `DEFAULT_REPLICATIONS`, `DEFAULT_SEED` |
| Số mẫu khi chạy nhanh và thư mục lưu | `QUICK_WARMUP`, `QUICK_ARRIVALS`, `QUICK_REPLICATIONS`, `QUICK_OUTPUT_DIR` |
| Thư mục lưu khi chạy đầy đủ | `FULL_OUTPUT_DIR` |

Ví dụ, đổi `SERVICE_RATE_PER_MINUTE` từ `40.0` thành `50.0` và đặt `QUICK_RUN = True`. Mỗi cấu hình cần λ < cμ. Lưu file rồi chạy:

```bash
python main.py
```

Với `QUICK_RUN = True`, mỗi lượt đo 1.000 yêu cầu sau 100 lượt khởi động và mỗi cấu hình lặp 3 lần. Kết quả được ghi vào `/tmp/csktm-ns3-demo` trên máy này. Đặt `QUICK_RUN = False` để chạy đầy đủ lại theo cấu hình trong file. Khi chỉnh thuật toán trong `mmc-queue.cc`, lưu file C++ rồi chạy cùng lệnh để chương trình tự biên dịch và mô phỏng.

## Khảo sát mở rộng theo tải và số worker

Đặt `EXTENDED_SWEEP = True` trong [config.py](config.py) rồi chạy `python main.py`. Chế độ này thêm các giá trị trong `EXTRA_LOAD_SERVERS` và `EXTRA_RHO_VALUES` vào thí nghiệm tăng tải. Với cấu hình ban đầu, lưới có 4 số worker (2, 4, 6, 8) và 8 mức tải (0,20 đến 0,95). Hai nguồn cho 64 cấu hình trên lưới. Thí nghiệm tăng worker ở λ cố định bổ sung 10 cấu hình, tổng cộng **74 cấu hình**.

- [Lưới tải và số worker](results_extended/figures/compare_models.png) hiển thị thời gian chờ trung bình của từng nguồn, số giây chờ giảm và chênh lệch xác suất chờ tính bằng điểm phần trăm. Khi so theo số worker trên lưới ở cùng ρ, λ tăng theo c vì λ = ρcμ.
- [Đồ thị tăng worker](results_extended/figures/worker_sweep.png) hiển thị cả 8 chỉ tiêu ở λ cố định. Các chỉ tiêu bổ sung gồm số yêu cầu trong hệ thống, mức sử dụng worker, thông lượng và thời gian phục vụ trung bình.

Chạy đầy đủ lưu 14 tệp vào `results_extended/`. Khi bật cả `QUICK_RUN` và `EXTENDED_SWEEP`, lệnh trên lưu lượt thử vào `/tmp/csktm-ns3-demo/extended`. Bộ 20 cấu hình trong `results/` dùng cùng sơ đồ thư mục, với 13 tệp.

## Trình tự báo cáo

1. Mở [mmc-queue.cc](mmc-queue.cc). Bắt đầu ở `main()` để chỉ ra hai node truyền gói UDP qua liên kết point-to-point. Theo dõi `NextInterval()` → `Receive()` → `StartJob()` → `Complete()`. Khi hết worker rảnh, yêu cầu vào cuối hàng. Worker vừa rảnh sẽ nhận yêu cầu đầu hàng.
2. Mở [main.py](main.py). Dùng `erlang_c()` và `mmc_metrics()` để tính giá trị chuẩn. Sau đó trình bày cách `run_simulation_sweep()` chạy từng cấu hình với các lần lặp độc lập.
3. Mở [tóm tắt](results/summary.md), [hình kiểm chứng M/M/c](results/figures/validate_MMc.png) và [hình so sánh hai nguồn](results/figures/compare_models.png). So sánh M/M/c với lý thuyết trước khi chuyển sang ảnh hưởng của nguồn đến.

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
| Cách đánh giá | So sánh mô phỏng với Erlang C | So sánh thực nghiệm với M/M/c ở cùng λ, μ, c |

M/M/c lý tưởng có tốc độ sinh λ và tốc độ chết min(n,c)μ ở trạng thái n. Với D/M/c, cần biết thêm thời gian tới lượt đến kế tiếp để mô tả tiến trình. Vì vậy riêng số yêu cầu trong hệ thống không còn là quá trình sinh–tử Markov như trong M/M/c.

Theo [Chương 3, slide 44–50](../Lecturer/03-Queueing%20Theory.pdf), đặt a = λ/μ và ρ = a/c. Với M/M/c, ta có

```text
                 a^c / [c! (1-ρ)]
P(chờ) = -------------------------------------
          Σ(n=0..c-1) a^n/n! + a^c/[c!(1-ρ)]

Tq = P(chờ) / (cμ - λ)      Nq = λTq      T = Tq + 1/μ
```

**Bài 3.3, slide 93.** Với c = 4, λ = 120 yêu cầu/phút, μ = 40 yêu cầu/phút/worker, ta có ρ = 0,75. Hệ thống ổn định. Erlang C cho P(chờ) = 50,9434%, Nq = 1,528302, Tq = 0,764151 s và T = 2,264151 s. Nguồn đến đều là phần mở rộng để khảo sát một tiến trình đến ngoài Poisson.

## Hai thí nghiệm

| Thí nghiệm | Giữ cố định | Thay đổi |
|---|---|---|
| Tăng tải (`load_sweep`) | c = 4, μ = 40/phút/worker | ρ = 0,2 · 0,4 · 0,6 · 0,8 · 0,9 với λ = ρcμ |
| Tăng worker (`server_sweep`) | λ = 120/phút, μ = 40/phút/worker | c = 4, 5, 6, 7, 8 |

Mỗi thí nghiệm chạy cả hai nguồn. Mặc định có **20 cấu hình × 5 lần lặp × 100.000 yêu cầu đo = 10.000.000 yêu cầu**. Tính cả 5.000 yêu cầu khởi động mỗi lần chạy, tổng cộng có 10.500.000 gói UDP. Các tham số nằm trong [config.py](config.py). Python đổi tốc độ từ phút sang giây trước khi gọi C++.

### Cách đo

- Mỗi lần chạy bắt đầu với hàng rỗng. Sau khởi động, server giữ trạng thái hàng, đo đúng nhóm yêu cầu tiếp theo rồi xử lý hết phần còn lại sau khi nguồn dừng.
- P(chờ) là tỷ lệ yêu cầu phải vào hàng. Tq tính từ lúc server nhận gói tới lúc bắt đầu phục vụ. T tính tới lúc hoàn tất. Độ trễ mạng được đo riêng. Liên kết nhanh giúp hạn chế sai lệch khoảng đến do tuần tự hóa gói.
- `Integrate()` tích phân số yêu cầu trong hàng và số worker bận theo thời gian. Cửa sổ đo Nq, số yêu cầu trong hệ thống, mức sử dụng và thông lượng bắt đầu ngay sau lượt khởi động cuối, kết thúc khi yêu cầu đo cuối cùng đến. Khi khởi động bằng 0, cửa sổ bắt đầu ở giây 0. Quan hệ Little có sai lệch biên trên cửa sổ hữu hạn.
- Thời lượng đo của nguồn Poisson là ngẫu nhiên. Với nguồn đều, thời lượng xấp xỉ n/λ do ns-3 làm tròn thời gian đến nanosecond. Khoảng đến dùng stream 0, thời gian phục vụ dùng stream 1. Seed gốc và số run xác định lần chạy để có thể tái lập.
- Khoảng tin cậy Student-t 95% tại từng điểm là `mean ± t(0,975, reps−1) × std / √reps`. Mỗi lần lặp độc lập đóng góp một mẫu. Các yêu cầu liên tiếp trong cùng lần chạy có thể tương quan.

## Kết quả mặc định

Cả 10.500.000 gói đều tới server. Trễ mạng lớn nhất quan sát được là 2,339 µs. Với M/M/c, 34/40 giá trị lý thuyết nằm trong khoảng tin cậy 95% tương ứng. Đây là thống kê mô tả cho các chỉ tiêu có tương quan, mỗi cấu hình có 5 lần lặp.

Bộ kiểm thử đạt 14/14. Lần chạy bàn giao ban đầu trên máy này mất khoảng 34 giây cho mô phỏng và 36 giây cho toàn bộ quy trình, chưa tính thời gian build thư viện.

| Chỉ tiêu | P(chờ) | Nq | Tq | T |
|---|---:|---:|---:|---:|
| Sai số tương đối trung bình so với Erlang C | 0,554% | 2,282% | 2,216% | 0,495% |

| Cấu hình | Tq M/M/c (s) | Tq D/M/c (s) | Giảm theo trung bình mẫu |
|---|---:|---:|---:|
| c = 4, ρ = 0,80 | 1,070702 | 0,402405 | 62,42% |
| c = 4, ρ = 0,90 | 3,017973 | 1,325044 | 56,09% |
| λ = 120/phút, c = 4 | 0,777763 | 0,249055 | 67,98% |
| λ = 120/phút, c = 6 | 0,050073 | 0,003698 | 92,61% |

Trong các cấu hình đã thử, thời gian chờ tăng theo tải và giảm khi thêm worker ở cùng λ. Nguồn đều có thời gian chờ trung bình thấp hơn. Tỷ lệ giảm mô tả các trung bình mẫu. Tại D/M/c, c = 4 và ρ = 0,20, chỉ 1/500.000 yêu cầu phải chờ nên ước lượng ở điểm này còn nhiều bất định. Nếu mẫu có 0 lượt chờ, xác suất chờ thực vẫn có thể dương.

![Kiểm chứng M/M/c](results/figures/validate_MMc.png)

![So sánh theo số worker](results/figures/compare_models.png)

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

`--skip-sim` dùng lại các số đo đã lưu để tính lý thuyết, đối chiếu và vẽ hình. `--only analytical` cập nhật `analytical/MMc.csv`. `--only sim` cập nhật bảng theo mô hình và dữ liệu từng lượt. Dùng `--only validate` và `--only plot` để cập nhật báo cáo và hình sau khi chạy riêng phần mô phỏng. Sau khi đổi cấu hình, chạy lại toàn bộ bằng `main.py`. Báo cáo tự động ghi số mẫu thực chạy. Các số ở mục kết quả trên là của lần chạy mặc định.

| Mã hỗ trợ | Chức năng |
|---|---|
| [config.py](config.py) | Các thông số để chỉnh khi chạy thí nghiệm |
| [lab/experiment.py](lab/experiment.py) | Tạo cấu hình, gọi C++, đọc và ghi CSV, tính trung bình và CI |
| [lab/report.py](lab/report.py) | Kiểm tra dữ liệu, đối chiếu Erlang C, so sánh hai nguồn và xuất báo cáo |
| [visualize.py](visualize.py) | Vẽ hình lý thuyết, mô phỏng, kiểm chứng, so sánh và tạo demo NetAnim |
| [lab/build.py](lab/build.py) | Dựng ns-3 và NetAnim |
| [tests/test_queue.py](tests/test_queue.py) | Kiểm tra công thức, FIFO, phục vụ song song, trace, số đếm và khả năng tái lập |

### Cấu trúc thư mục kết quả

| File | Cách sử dụng |
|---|---|
| [summary.md](results/summary.md) | Xem sai số, số lượt chờ và so sánh hai nguồn |
| [analytical/MMc.csv](results/analytical/MMc.csv) | Giá trị lý thuyết Erlang C cho M/M/c |
| [simulation/MMc.csv](results/simulation/MMc.csv) và [simulation/DMc.csv](results/simulation/DMc.csv) | Trung bình và KTC 95% của từng nguồn |
| [analytical_MMc.png](results/figures/analytical_MMc.png) | Hình lý thuyết M/M/c theo mức tải |
| [simulation_MMc.png](results/figures/simulation_MMc.png) và [simulation_DMc.png](results/figures/simulation_DMc.png) | Hai hình mô phỏng theo mức tải |
| [validate_MMc.png](results/figures/validate_MMc.png) và [compare_models.png](results/figures/compare_models.png) | Kiểm chứng Erlang C và đối chiếu hai nguồn |
| [animation/poisson.xml](results/animation/poisson.xml) và [animation/constant.xml](results/animation/constant.xml) | Mở trong NetAnim để xem hai nguồn đến |
| [raw/replications.csv](results/raw/replications.csv) và [raw/run_info.json](results/raw/run_info.json) | Kiểm tra từng lần lặp, cấu hình, phiên bản, hash mã C++, tổng số mẫu và kết quả kiểm chứng |

Mỗi CSV có một dòng cho mỗi cấu hình của mô hình. Dùng cột `experiment` để chọn `load_sweep` hoặc `server_sweep`. Ví dụ, `avg_wait_s` là thời gian chờ trung bình, còn `avg_wait_s_ci95_low` và `avg_wait_s_ci95_high` là hai cận KTC trong bảng mô phỏng.

Chương trình ghép các bảng theo cấu hình để tính sai số Erlang C, kiểm tra KTC và so sánh hai nguồn trong `summary.md`. Bản cũ theo tên `load_sweep.csv` và `server_sweep.csv` nằm trong [results_archive](results_archive/) để đối chiếu các tham chiếu trong báo cáo đã soạn.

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
