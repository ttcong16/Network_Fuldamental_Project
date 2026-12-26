# M/M/c/∞, D/M/c/∞ và M/D/c/∞ trên ns-3

**Khi giữ cùng λ, μ và số worker, thời gian chờ thay đổi thế nào nếu cho các yêu cầu đến đều hoặc phục vụ mỗi yêu cầu trong một thời gian cố định?** Cả ba mô hình dùng một hàng FIFO chung. M/M/c làm mốc so sánh. D/M/c chỉ thay đổi khoảng đến, M/D/c chỉ thay đổi thời gian phục vụ.

Xem [kết quả đã chạy](results/summary.md), [chín chỉ tiêu theo tải](results/figures/traffic_intensity.png) và [chín chỉ tiêu theo số worker](results/figures/number_of_servers.png).

## Chạy đồ án

```bash
cd /home/thanhcong/Documents/CSKTM/CSKTM-mmc-queue-2026.1
source .venv/bin/activate
python main.py
```

Lệnh `python main.py` đọc [config.py](config.py) và tự build `mmc-queue.cc` lần đầu hoặc sau khi file C++ thay đổi. Mặc định chương trình chạy đủ 135 cấu hình của hai thí nghiệm với **5/5/32 lượt** cho M/M/c, D/M/c và M/D/c, rồi lưu 24 tệp trong `results/`. Trên máy mới, xem [cách cài đặt](#cài-đặt-trên-máy-mới) để chuẩn bị môi trường Python và công cụ build.

## Đổi cấu hình khi báo cáo

Mở [config.py](config.py), chỉnh phần cấu hình rồi lưu.

| Muốn đổi | Biến cần sửa |
|---|---|
| Tốc độ phục vụ μ của mỗi worker, theo yêu cầu/phút | `SERVICE_RATE_PER_MINUTE` |
| Dãy số worker và các mức tải trong thí nghiệm theo c và ρ | `LOAD_SERVER_VALUES`, `RHO_VALUES`. Chương trình tính λ = ρcμ. |
| Tốc độ đến λ theo yêu cầu/phút và dãy số worker trong thí nghiệm tăng worker | `FIXED_ARRIVAL_RATE_PER_MINUTE`, `SERVER_VALUES` |
| Số byte dữ liệu UDP cố định cho mỗi yêu cầu | `REQUEST_BYTES` (mặc định 64 byte) |
| Băng thông và độ trễ liên kết | `LINK_DATA_RATE`, `LINK_DELAY` |
| Số lượt khởi động, số mẫu đo và seed | `DEFAULT_WARMUP`, `DEFAULT_ARRIVALS`, `DEFAULT_SEED` |
| Số lần lặp theo mô hình | `DEFAULT_REPLICATIONS`, với các khóa `poisson` (M/M/c), `constant` (D/M/c) và `mdc` (M/D/c) |
| Số lượt chờ tối thiểu để một điểm được tính vào sai số tương đối trung bình | `MIN_WAITS_FOR_RELATIVE_ERROR` |
| Số mẫu khi chạy nhanh và thư mục lưu | `QUICK_WARMUP`, `QUICK_ARRIVALS`, `QUICK_REPLICATIONS`, `QUICK_OUTPUT_DIR` |
| Thư mục lưu khi chạy đầy đủ | `FULL_OUTPUT_DIR` |

Ví dụ, đổi `SERVICE_RATE_PER_MINUTE` từ `40.0` thành `50.0` và đặt `QUICK_RUN = True`. Mỗi cấu hình cần λ < cμ. Lưu file rồi chạy:

```bash
python main.py
```

Với `QUICK_RUN = True`, mỗi lượt đo 1.000 yêu cầu sau 100 lượt khởi động và mỗi cấu hình lặp 3 lần. Kết quả được ghi vào `/tmp/csktm-ns3-demo` trên máy này. Đặt `QUICK_RUN = False` để chạy đầy đủ. Mỗi lượt dùng seed xác định từ tên cấu hình và chỉ số lần lặp. Nếu có điểm vi phạm λ < cμ, chương trình dừng và báo tên điểm cùng biến cần sửa. Khi chỉnh thuật toán trong `mmc-queue.cc`, lưu file C++ rồi chạy cùng lệnh để chương trình tự biên dịch và mô phỏng.

### Giữ kết quả cũ bằng `--output`

Mỗi lần chạy, chương trình ghi đè các tệp trong thư mục kết quả và không tự sao lưu bản cũ. Để thử cấu hình mới mà vẫn giữ nguyên `results/`, thêm `--output` để ghi vào một thư mục khác:

```bash
python main.py --output results_mu50
```

Thư mục `results_mu50/` được tạo trong thư mục project và có đủ 24 tệp giống cấu trúc của `results/`. `--output` chỉ đổi nơi lưu. Số mẫu vẫn theo `QUICK_RUN`, và tham số vẫn lấy từ config.py. Chạy lại với cùng `--output` sẽ ghi đè thư mục đó. Các lệnh `--skip-sim` và `--only` cũng nhận `--output` để làm việc trên thư mục này, ví dụ `python main.py --skip-sim --output results_mu50`. Riêng `visualize.py` không có `--output`: tệp XML luôn được ghi vào `results/animation/`, hoặc `QUICK_OUTPUT_DIR` khi `QUICK_RUN = True`.

## Trình tự báo cáo

1. Mở [mmc-queue.cc](mmc-queue.cc). Bắt đầu ở `main()` để chỉ ra hai node truyền gói UDP qua liên kết point-to-point. Theo dõi `NextInterval()` → `Receive()` → `StartJob()` → `Complete()`. Khi hết worker rảnh, yêu cầu vào cuối hàng. Worker vừa rảnh sẽ nhận yêu cầu đầu hàng.
2. Mở [lab/theory.py](lab/theory.py). Ba hàm `mmc_metrics()`, `dmc_metrics()`, `mdc_metrics()` tính xác suất chờ và thời gian chờ. Hàm `metrics_from_wait()` tính các đại lượng còn lại. Hàm `run_simulation_experiments()` trong [main.py](main.py) gọi ns-3 cho mỗi cấu hình và lần lặp.
3. Đối chiếu từng mô hình với lý thuyết qua [M/M/c](results/figures/validate_MMc.png), [D/M/c](results/figures/validate_DMc.png) và [M/D/c](results/figures/validate_MDc.png). Tiếp theo, mở [đồ thị so sánh](results/figures/traffic_intensity.png) để phân tích tác động của từng thay đổi.

## Mô hình và công thức

```text
Client ─── UDP 64 byte qua liên kết 1 Gbps, 1 µs ───► Server
                                                     FIFO chung → c worker → hoàn tất
```

Một gói UDP đại diện cho một yêu cầu. Ứng dụng server có hàng chờ không giới hạn và c worker giống nhau. Thời gian phục vụ độc lập với kích thước gói. Cả ba mô hình cần ρ = λ/(cμ) < 1 để có trạng thái ổn định.

| Thuộc tính | M/M/c/∞ | D/M/c/∞ | M/D/c/∞ |
|---|---|---|---|
| Khoảng giữa hai lượt đến | Mũ, trung bình 1/λ | Cố định 1/λ | Mũ, trung bình 1/λ |
| Thời gian phục vụ | Mũ, trung bình 1/μ | Mũ, trung bình 1/μ | Cố định 1/μ |
| Phương pháp lý thuyết | Erlang C | Xích Markov tại lượt đến | Xích Markov theo bước 1/μ |
| `arrival_model` | `poisson` | `constant` | `poisson` |
| `service_model` | `exponential` | `exponential` | `deterministic` |
| `model` trong CSV | `poisson` | `constant` | `mdc` |

Dùng cột `model` để lọc từng hàng đợi. Hai mã cũ được giữ nguyên để tái lập các lần chạy trước.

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

### Lý thuyết M/D/c/∞

Trong `mdc_metrics()`, đặt D = 1/μ và gọi Xₙ là số yêu cầu trong hệ thống tại thời điểm nD. Trong D giây tiếp theo, mọi yêu cầu đang được phục vụ sẽ hoàn tất. Yêu cầu mới đến trong khoảng này cần trọn D giây phục vụ nên chưa thể hoàn tất. Do đó, theo [van Leeuwaarden, *Queueing Models for Cable Access Networks*, mục 2.1, công thức (2.1)](https://research.tue.nl/files/2250534/200511528.pdf#page=29),

```text
Aₙ ~ Poisson(λ/μ)
Xₙ₊₁ = max(Xₙ − c, 0) + Aₙ
P[i, j] = Pr(Aₙ = j − max(i − c, 0))
```

Giải πP = π với tổng π bằng 1. Dòng đến Poisson nhìn thấy phân phối trạng thái theo thời gian (PASTA), do đó P(chờ) = Σ(j≥c) πⱼ. Số yêu cầu chờ trung bình Nq = Σⱼ max(j−c, 0)πⱼ. Theo Little, Tq = Nq/λ và T = Tq + 1/μ.

Công thức chuyển trạng thái áp dụng cho hàng vô hạn. Để giải số, chương trình gộp phần đuôi vào trạng thái cuối ở c + k, chọn k để exp(−2(1−ρ)k) ≤ 10⁻¹⁵. Đây là cận xác suất đuôi của hàng chờ. Hàng FIFO của ns-3 vẫn không giới hạn. Với c = 1, kết quả phải khớp P(chờ) = ρ và Tq = ρ/[2μ(1−ρ)] như [Chương 3, slide 65–67](../Lecturer/03-Queueing%20Theory.pdf). Với c > 1, chương trình giải trực tiếp xích M/D/c.

## Hai thí nghiệm

| Thí nghiệm | Giữ cố định | Thay đổi |
|---|---|---|
| Lưới tải và số worker (`load_sweep`) | μ = 40 yêu cầu/phút/worker | c ∈ {1, 2, 4, 6, 8}, ρ ∈ {0,20 / 0,40 / 0,50 / 0,60 / 0,75 / 0,80 / 0,90 / 0,95}, λ = ρcμ |
| Tăng worker (`server_sweep`) | λ = 120/phút, μ = 40/phút/worker | c = 4, 5, 6, 7, 8 |

Lưới tải có 120 cấu hình (5 số worker × 8 mức tải × 3 mô hình). Thí nghiệm λ cố định có 15 cấu hình. Mỗi mô hình có 45 cấu hình. M/M/c và D/M/c lặp 5 lần mỗi cấu hình, còn M/D/c lặp 32 lần. Mỗi lần bỏ qua 5.000 yêu cầu khởi động rồi đo 100.000 yêu cầu. Tổng cộng có **1.890 lần chạy, 189.000.000 yêu cầu đo và 198.450.000 gói UDP**. Python đổi tốc độ từ phút sang giây trước khi gọi C++.

- [So sánh lý thuyết](results/figures/compare_models.png) dùng màu để phân biệt c và kiểu nét để phân biệt mô hình.
- [So sánh theo tải](results/figures/traffic_intensity.png) dùng c = 4 theo Bài 3.3. Nếu thay lưới và bỏ c = 4, hình chọn giá trị c gần 4 nhất.
- [So sánh theo số worker](results/figures/number_of_servers.png) giữ λ = 120 yêu cầu/phút. Hai hình chín chỉ tiêu dùng đường cho lý thuyết và điểm cho trung bình ns-3. Các đường lý thuyết trùng nhau được vẽ chung bằng màu xám. Các điểm cùng hoành độ trên đường chung được dịch nhẹ sang hai bên để dễ nhìn.

Các hình `validate_*.png` cũng dùng đường lý thuyết và điểm trung bình ns-3. Tra KTC 95% trong [bảng kiểm chứng](results/summary.md) và [các bảng CSV mô phỏng](results/simulation/).

### Cách đo

- Mỗi lần chạy bắt đầu với hàng rỗng. Sau khởi động, server giữ trạng thái hàng, đo đúng nhóm yêu cầu tiếp theo rồi xử lý hết phần còn lại sau khi nguồn dừng.
- P(chờ) là tỷ lệ yêu cầu phải vào hàng. Tq tính từ lúc server nhận gói tới lúc bắt đầu phục vụ. T tính tới lúc hoàn tất. Độ trễ mạng được đo riêng. Liên kết nhanh giúp hạn chế sai lệch khoảng đến do tuần tự hóa gói.
- `Integrate()` tích phân số yêu cầu trong hàng và số worker bận theo thời gian. Cửa sổ đo Nq, số yêu cầu trong hệ thống, mức sử dụng và thông lượng bắt đầu ngay sau lượt khởi động cuối, kết thúc khi yêu cầu đo cuối cùng đến. Khi khởi động bằng 0, cửa sổ bắt đầu ở giây 0. Quan hệ Little có sai lệch biên trên cửa sổ hữu hạn.
- Thời lượng đo của nguồn Poisson là ngẫu nhiên. Với nguồn đều, thời lượng xấp xỉ n/λ do ns-3 làm tròn thời gian đến nanosecond. Khoảng đến dùng stream 0, thời gian phục vụ dùng stream 1. Seed gốc và số run xác định lần chạy để có thể tái lập.
- Khoảng tin cậy Student-t 95% tại từng điểm là `mean ± t(0,975, reps−1) × std / √reps`. Mỗi lần lặp độc lập đóng góp một mẫu. Các yêu cầu liên tiếp trong cùng lần chạy có thể tương quan.

### Chín chỉ tiêu và cách tính thông lượng

Bốn chỉ tiêu chính là P(chờ), Nq, Tq và T. Năm chỉ tiêu còn lại là số yêu cầu trong hệ thống, mức sử dụng worker, số yêu cầu hoàn tất mỗi giây, thời gian phục vụ trung bình và **Throughput (Mbps)**. Các bảng mô phỏng lưu trung bình, độ lệch chuẩn, sai số chuẩn và KTC 95% cho cả chín chỉ tiêu.

```text
throughput_rps  = departures_in_window / measurement_s
throughput_mbps = throughput_rps × REQUEST_BYTES × 8 / 1.000.000
```

Chỉ tính dữ liệu UDP của các yêu cầu hoàn tất trong cửa sổ đo. Loại trừ tiêu đề giao thức và các lượt hoàn tất sau cửa sổ đo. Với hàng ổn định, thông lượng lý thuyết bằng λ yêu cầu/giây. Ở λ = 120 yêu cầu/phút và 64 byte/yêu cầu, cả ba mô hình đều đạt 2 × 64 × 8 / 10⁶ = **0,001024 Mbps** theo lý thuyết. Tăng số worker ở cùng λ chủ yếu làm giảm thời gian chờ.

## Kết quả mặc định

Cả 198.450.000 gói đều đến server. Trễ mạng lớn nhất quan sát được là 2,496 µs. Bảng dưới dùng 45 cấu hình × 4 chỉ tiêu chính cho mỗi mô hình. KTC 95% được tính riêng từng điểm từ 5 lượt độc lập cho M/M/c và D/M/c, 32 lượt cho M/D/c. Khi đọc tỷ lệ chứa chuẩn, cần xét cả số lượt dùng để tính mỗi KTC.

| Mô hình | Lý thuyết trong KTC 95% | Sai số tương đối trung bình P(chờ) | Nq | Tq | T |
|---|---:|---:|---:|---:|---:|
| M/M/c | 167/180 | 0,846% | 2,527% | 2,499% | 0,683% |
| D/M/c | 156/180 | 7,404% | 7,503% | 7,502% | 0,510% |
| M/D/c | 173/180 | 0,233% | 0,554% | 0,533% | 0,151% |

Bốn cấu hình D/M/c có dưới 100 lượt chờ trong 500.000 yêu cầu đo. Giá trị lý thuyết rất gần 0 khiến sai số tương đối tăng mạnh. Với 41 cấu hình còn lại, sai số Tq trung bình là 2,328%. [Báo cáo tự động](results/summary.md) ghi rõ cả hai cách tổng hợp cùng bảng kiểm tra D/M/1 và M/D/1.

### Bài 3.3 với bốn worker

Dùng các dòng `servers_c4_*` của `server_sweep`, λ = 120 yêu cầu/phút và μ = 40 yêu cầu/phút/worker, tức ρ = 0,75. Mỗi yêu cầu M/D/c chiếm một worker đúng 1,5 giây.

| Mô hình | P(chờ) lý thuyết | Tq lý thuyết (s) | Tq ns-3 (s) | KTC 95% Tq (s) | Throughput ns-3 (Mbps) |
|---|---:|---:|---:|---:|---:|
| M/M/4 | 50,9434% | 0,764151 | 0,777763 | [0,757492 – 0,798034] | 0,001026348 |
| D/M/4 | 30,2236% | 0,249427 | 0,249055 | [0,235532 – 0,262577] | 0,001024010 |
| M/D/4 | 49,0437% | 0,400442 | 0,399783 | [0,395892 – 0,403675] | 0,001023961 |

Ở cấu hình này, cố định thời gian phục vụ giúp giảm Tq lý thuyết **47,60%** so với M/M/4, dù xác suất chờ chỉ giảm khoảng 1,90 điểm phần trăm. Cố định khoảng đến cho Tq nhỏ nhất trong ba mô hình tại đây. Tq lý thuyết của M/D/4 nằm trong KTC của `server_sweep`. Ở `load_sweep`, cùng thông số nhưng dùng seed độc lập, trung bình là 0,398983 giây với KTC [0,395866 – 0,402100], cũng chứa giá trị lý thuyết.

![So sánh chín chỉ tiêu theo tải](results/figures/traffic_intensity.png)

![So sánh chín chỉ tiêu theo số worker](results/figures/number_of_servers.png)

## Chạy từng phần và kiểm tra bằng lệnh tùy chọn

```bash
.venv/bin/python main.py --n 100000 --warmup 5000 --seed 2026
.venv/bin/python main.py --only analytical
.venv/bin/python main.py --only sim
.venv/bin/python main.py --only validate
.venv/bin/python main.py --only plot
.venv/bin/python main.py --skip-sim
.venv/bin/python main.py --output results_mu50
.venv/bin/python -m unittest discover -s tests -v
```

`--output <thư mục>` ghi kết quả vào thư mục đó thay vì `results/`. Có thể kết hợp với mọi lệnh `main.py` ở trên (xem [Giữ kết quả cũ bằng `--output`](#giữ-kết-quả-cũ-bằng---output)). `--reps N` đặt cùng số lượt lặp cho cả ba mô hình. Để tái lập 5/5/32, giữ `QUICK_RUN = False` và chạy với số lượt mặc định trong `config.py`. `--skip-sim` dùng lại số đo đã lưu, tạo lại các bảng lý thuyết, kiểm chứng rồi vẽ hình. `--only analytical` cập nhật ba bảng lý thuyết trong `analytical/`. `--only sim` cập nhật bảng theo mô hình và dữ liệu từng lượt. Dùng `--only validate` và `--only plot` để cập nhật báo cáo và hình sau khi chạy riêng phần mô phỏng. Sau khi đổi cấu hình, chạy lại toàn bộ bằng `main.py`. Nếu đổi lưới cấu hình mà chỉ chạy `--skip-sim`, chương trình báo `Missing configurations` thay vì ghi lý thuyết lệch với số đo cũ. Báo cáo tự động ghi số mẫu thực chạy. Các số ở mục kết quả trên là của lần chạy mặc định.

| Mã hỗ trợ | Chức năng |
|---|---|
| [config.py](config.py) | Các thông số để chỉnh khi chạy thí nghiệm |
| [lab/experiment.py](lab/experiment.py) | Tạo cấu hình, gọi C++, đọc và ghi CSV, tính trung bình và CI |
| [lab/theory.py](lab/theory.py) | Tính chuẩn M/M/c, D/M/c và M/D/c để sinh bảng và kiểm chứng lại |
| [lab/report.py](lab/report.py) | Kiểm tra dữ liệu gốc, tính lại chuẩn lý thuyết và xuất báo cáo |
| [visualize.py](visualize.py) | Vẽ hình lý thuyết, mô phỏng, kiểm chứng, so sánh và tạo demo NetAnim |
| [lab/build.py](lab/build.py) | Dựng ns-3 và NetAnim |
| [tests/test_queue.py](tests/test_queue.py) | Kiểm tra Erlang C, D/M/1, M/D/1, M/D/4, thông lượng, FIFO, phục vụ song song, trace, số đếm và khả năng tái lập |

### Cấu trúc thư mục kết quả

| File | Cách sử dụng |
|---|---|
| [summary.md](results/summary.md) | Các phép kiểm tra, sai số, thời gian chờ và thông lượng |
| [MMc.csv](results/analytical/MMc.csv), [DMc.csv](results/analytical/DMc.csv), [MDc.csv](results/analytical/MDc.csv) trong `analytical/` | Giá trị lý thuyết, kèm σ cho D/M/c |
| [MMc.csv](results/simulation/MMc.csv), [DMc.csv](results/simulation/DMc.csv), [MDc.csv](results/simulation/MDc.csv) trong `simulation/` | Thống kê từng mô hình |
| `analytical_*.png`, `simulation_*.png` và `validate_*.png` trong [figures/](results/figures/) | Mỗi mô hình có ba hình theo tải, lần lượt là lý thuyết, mô phỏng và kiểm chứng |
| [compare_models.png](results/figures/compare_models.png), [traffic_intensity.png](results/figures/traffic_intensity.png), [number_of_servers.png](results/figures/number_of_servers.png) | So sánh ba mô hình ở cùng thông số |
| [poisson.xml](results/animation/poisson.xml), [constant.xml](results/animation/constant.xml), [mdc.xml](results/animation/mdc.xml) | Mở trong NetAnim để xem từng mô hình |
| [raw/replications.csv](results/raw/replications.csv) và [raw/run_info.json](results/raw/run_info.json) | Kiểm tra từng lần lặp, cấu hình, phiên bản, hash mã C++, tổng số mẫu và kết quả kiểm chứng |

Mỗi CSV trong `analytical/` và `simulation/` có một dòng cho mỗi cấu hình của mô hình. Dùng cột `experiment` để chọn `load_sweep` hoặc `server_sweep`. Ví dụ, `avg_wait_s` là thời gian chờ trung bình, còn `avg_wait_s_ci95_low` và `avg_wait_s_ci95_high` là hai cận KTC trong bảng mô phỏng.

Bước `--only validate` đọc lưới đã lưu trong manifest và tính lại chuẩn của cả ba mô hình, gồm chín chỉ tiêu và `sigma` của D/M/c. Nếu một giá trị lý thuyết đã lưu sai, chương trình báo tệp, cấu hình và cột trước khi ghi báo cáo. Với dữ liệu hợp lệ, chương trình ghép các bảng để tính sai số, kiểm tra KTC và so sánh ba hàng đợi trong `summary.md`.

Khi kiểm tra, `network_sent == network_received`, `arrivals == cohort_completed` và `flow_residual == 0`. Chương trình đối chiếu cấu hình, loại nguồn và seed, sau đó tính lại mean, std, SE và CI từ các lần chạy.

### Tham số C++ và demo NetAnim

```bash
.deps/ns-3.41/ns3 run "mmc-queue --arrivalModel=poisson --servers=4 --lambda=2 --mu=0.6666666666666666 --warmup=5000 --arrivals=100000 --baseSeed=2026 --run=1"
.venv/bin/python visualize.py --arrival-model poisson
.venv/bin/python visualize.py --arrival-model constant
.venv/bin/python visualize.py --model mdc
```

Để chạy M/D/c trực tiếp từ C++, dùng `--arrivalModel=poisson --serviceModel=deterministic`. Thêm `--traceFile=jobs.csv --queueTrace=queue.csv` vào chuỗi tham số C++ để lưu từng yêu cầu và trạng thái hàng đợi, hoặc `--pcapPrefix=demo` để xem gói bằng Wireshark. Trace gồm cả khởi động và phần xử lý sau khi nguồn dừng. `RecordState()` chỉ ghi lại trạng thái.

Demo mặc định dùng c = 4, ρ = 0,90, 200 yêu cầu và 0 lượt khởi động. Có thể chỉnh `--servers`, `--rho`, `--arrivals`, `--run` và `--no-open`. Do λ = ρcμ, đổi c ở cùng ρ cũng đổi λ. Mỗi lần chạy `visualize.py` chỉ cập nhật XML của mô hình được chọn trong `results/animation/`. Thêm `--no-open` để tạo XML rồi thoát.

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

Để cài thêm giao diện xem lại demo, chạy `python main.py --build-netanim`. Lệnh này dựng NetAnim 3.109 cho Ubuntu 24.04, dùng Qt runtime của máy và tải các file phát triển Qt cục bộ khi thiếu qmake. Mục “CSKTM M-M-c - NetAnim” trong danh sách ứng dụng mở demo Poisson. Các thư viện Python cần cài nằm trong [requirements.txt](requirements.txt).

Project vận dụng cách khởi động, lặp và đối chiếu từ `mm1.py`, cách ghi trace và CSV từ `network_lab.cc`, cùng cách lập lịch sự kiện từ `window_lab.cc` trong [lab_materials](../lab_materials/). Mẫu mạng ghi ns-3.47. Project sử dụng ns-3.41.
