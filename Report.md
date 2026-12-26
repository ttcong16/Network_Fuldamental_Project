# So sánh M/M/c/∞, D/M/c/∞ và M/D/c/∞ bằng ns-3

**Cho yêu cầu đến đều hay cố định thời gian phục vụ sẽ giảm thời gian chờ nhiều hơn?** Đồ án lấy máy chủ web trong Bài 3.3 làm mốc. Mỗi gói UDP là một yêu cầu. Một hàng FIFO chung cấp việc cho $c$ worker giống nhau. Nhóm giữ nguyên $\lambda$, $\mu$ và $c$ khi so sánh ba mô hình tại một điểm.

| Thay đổi so với M/M/c/∞ | Mô hình | $T_q$ lý thuyết | $T_q$ ns-3 | Mức giảm $T_q$ lý thuyết |
|---|---|---:|---:|---:|
| Giữ nguồn Poisson và thời gian phục vụ mũ | M/M/4/∞ | 0,764151 s | 0,777763 s | Mốc so sánh |
| Cho một yêu cầu đến đúng mỗi 0,5 s | D/M/4/∞ | 0,249427 s | 0,249055 s | 67,36% |
| Cho mỗi yêu cầu chiếm một worker đúng 1,5 s | M/D/4/∞ | 0,400442 s | 0,399783 s | 47,60% |

Các số đo trên lấy từ [thí nghiệm tăng worker](#hinh-12) tại $\lambda=120$ yêu cầu/phút, $\mu=40$ yêu cầu/phút/worker và $c=4$. **D/M/4 có thời gian chờ thấp nhất ở điểm này.** Cả ba mô hình đều phục vụ trung bình 2 yêu cầu/s theo lý thuyết, tương ứng **0,001024 Mbps** dữ liệu ứng dụng. Giảm chờ và tăng thông lượng là hai mục tiêu khác nhau.

**Cách dùng báo cáo khi bảo vệ.** Bắt đầu với [phép tính Bài 3.3](#bai-33), mở [Hình 10](#hinh-10) để giải thích ba mô hình, [Hình 11](#hinh-11) để chỉ ra tác động của tải và [Hình 12](#hinh-12) để chọn số worker. Khi được hỏi về cách đo, có thể [tính lại một dòng ns-3](#dong-tho) ngay từ dữ liệu gốc.

1. [Cơ sở lý thuyết](#ly-thuyet) và [cách tính M/D/c/∞](#ly-thuyet-mdc)
2. [Pipeline và chín chỉ tiêu](#pipeline), gồm [cách tính throughput](#throughput)
3. [Kết quả và cách đọc 12 hình](#ket-qua)
4. [Cấu trúc thư mục và 24 tệp kết quả](#thu-muc)
5. [Tra cứu mã nguồn theo từng hàm](#ma-nguon)
6. [Kịch bản trình bày, cách kiểm tra và câu hỏi bảo vệ](#bao-ve)
7. [Tài liệu tham chiếu](#tai-lieu)

<a id="ly-thuyet"></a>

## 1. Cơ sở lý thuyết của ba hàng đợi

### 1.1 Từ một hệ thống mạng đến bài toán hàng đợi

**Node** là một thiết bị hoặc một điểm trong mô hình mạng. **Liên kết** truyền dữ liệu giữa các node. **Gói tin** là một đơn vị dữ liệu được truyền. Khi nhiều gói hoặc yêu cầu cùng cần một tài nguyên hữu hạn, những yêu cầu chưa được phục vụ ngay có thể phải đợi. Chương 1 đặt bài toán đánh giá hiệu năng từ các giới hạn như băng thông và bộ đệm. Trong đồ án, tài nguyên được khảo sát là số worker xử lý yêu cầu tại máy chủ. [Chương 1, slide 7–11](../Lecturer/01-Introduction.pdf#page=7)

**Mô hình hóa** là chọn các đặc điểm cần giữ lại để trả lời câu hỏi. Chương 2 phân biệt đo trên hệ thật, mô phỏng, giả lập và phân tích. Đồ án tạo tải tổng hợp và dùng hai cách song song. **Phân tích** dùng toán để tìm giá trị dài hạn. **Mô phỏng** tạo từng lần gửi, nhận và hoàn tất, rồi tính số đo trên các lần chạy hữu hạn. Đối chiếu hai cách cho biết mô phỏng tái hiện tốt đến đâu các giả thiết đã đặt ra. Các chỉ tiêu lấy từ bài giảng gồm thời gian phục vụ, thời gian lưu trong hệ, số yêu cầu đang đợi và thông lượng. [Chương 2, slide 7–12](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=7)

Mạng trong Chương 4 được biểu diễn bằng đồ thị $G=\{V,E\}$, trong đó $V$ là tập node và $E$ là tập liên kết. Hai node kề nhau có chung liên kết. **Đường đi** là chuỗi liên kết nối nguồn đến đích. **Định tuyến** chọn đường theo tiêu chí, chẳng hạn chi phí hoặc số chặng. Đồ án có hai node cùng mạng con và một đường trực tiếp. Phần mạng dùng địa chỉ IPv4 để giao gói đến socket UDP của server. Hàng đợi nghiên cứu nằm tại ứng dụng server, sau khi gói đã đến đích. Bài toán chọn giữa nhiều đường của Chương 4 nằm ngoài topology này. [Chương 4, slide 4, 6–7, 15–16](../Lecturer/04-Routing.pdf#page=4)

### 1.2 Xác suất và quá trình đến

Một **biến ngẫu nhiên** gán một giá trị số cho mỗi kết quả của phép thử. $\Omega$ là không gian mẫu, tức tập kết quả có thể xảy ra. Ví dụ, số gói đến trong một giây là biến rời rạc. Thời gian phục vụ mũ là một biến ngẫu nhiên liên tục. Với M/D/c, thời gian phục vụ nhận một giá trị duy nhất. Với biến rời rạc, $p(x_i)$ là xác suất $X$ nhận giá trị $x_i$. Với biến liên tục, $f(x)$ là mật độ và xác suất trên một khoảng bằng diện tích dưới đường mật độ.

$$
\begin{aligned}
P(x_0\le X\le x_1) &= \int_{x_0}^{x_1} f(x)\,\mathrm{d}x,\\
F_X(t) &= P(X\le t).
\end{aligned}
$$

**Kỳ vọng** $E(X)$ là giá trị trung bình theo phân phối. **Phương sai** $\operatorname{Var}(X)$ đo độ biến thiên quanh kỳ vọng. **Độ lệch chuẩn** $\sigma(X)$ có cùng đơn vị với $X$. Các mẫu **i.i.d.** độc lập và có cùng phân phối. Hai công thức kỳ vọng dưới đây lần lượt dùng cho biến rời rạc và biến liên tục. Đồ án giả thiết các thời gian phục vụ độc lập với nhau và với quá trình đến. [Chương 2, slide 13–21](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=13)

$$
\begin{aligned}
E(X)
  &= \sum_{x_i\in\Omega} x_i\,p(x_i),\\
E(X)
  &= \int_{\Omega} x\,f(x)\,\mathrm{d}x,\\
\operatorname{Var}(X)
  &= \sigma^2(X)
   = E\!\left[(X-E(X))^2\right],\\
\sigma(X)
  &= \sqrt{\operatorname{Var}(X)}.
\end{aligned}
$$

**Phân phối mũ.** Slide 27 dùng $\lambda>0$ làm tham số tốc độ. Với $x,u,t\ge0$, mật độ, kỳ vọng, phương sai và tính không nhớ được viết như sau. Khi áp dụng phân phối mũ để mô hình hóa thời gian phục vụ, tham số tốc độ là $\mu$. [Chương 2, slide 27](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=27)

$$
\begin{aligned}
f(x) &= \lambda e^{-\lambda x},\\
E(X) &= \frac{1}{\lambda},\\
\sigma^2(X) &= \frac{1}{\lambda^2},\\
P(X\le u+t\mid X>u)
  &= 1-e^{-\lambda t}\\
  &= P(X\le t).
\end{aligned}
$$

Điều kiện $X>u$ nói công việc đã chạy được $u$ giây mà vẫn chưa xong. Xác suất phần thời gian còn lại không quá $t$ giây bằng xác suất một việc mới kết thúc trong $t$ giây. Với phục vụ mũ, tính không nhớ này cho phép dùng số worker đang bận để tính tốc độ hoàn tất tức thời. Nếu cộng $n$ khoảng mũ độc lập cùng tốc độ $\lambda$, tổng có phân phối Gamma với tham số dạng nguyên $n$, còn gọi là Erlang, và kỳ vọng $n/\lambda$. [Chương 2, slide 29–30](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=29)

**Quá trình Poisson.** Trong Chương 2, $N(t)$ là số sự kiện đã xảy ra đến thời điểm $t$. Số đếm trên hai khoảng rời nhau độc lập. Phân phối của số đếm trên một khoảng chỉ phụ thuộc độ dài khoảng đó. Với khoảng rất ngắn $h$, số hạng $o(h)$ tiến về 0 nhanh hơn $h$. Khi sang mô hình hàng đợi của Chương 3, $N(t)$ sẽ mang nghĩa **số yêu cầu đang có trong hệ**, còn số đến tích lũy đổi sang $A(t)$ theo slide 13. [Chương 2, slide 35–44](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=35) · [Chương 3, slide 9, 13](../Lecturer/03-Queueing%20Theory.pdf#page=9)

$$
\begin{aligned}
P\!\left(N(h)=1\right)
  &= \lambda h+o(h),\\
P\!\left(N(h)\ge2\right)
  &= o(h),\\
P\!\left(N(t)=k\right)
  &= \frac{(\lambda t)^k}{k!}\,e^{-\lambda t},
  \qquad k=0,1,2,\ldots,\\
E\!\left(N(t)\right)
  &= \operatorname{Var}\!\left(N(t)\right)
   = \lambda t.
\end{aligned}
$$

Trong slide 44, $t_i$ là thời điểm xảy ra sự kiện thứ $i$ và $T$ là khoảng cách giữa hai sự kiện liên tiếp. Vì vậy, số lượt trong một khoảng có phân phối **Poisson**, còn độ dài khoảng giữa hai lượt liên tiếp có phân phối **mũ**. C++ lấy mẫu trực tiếp khoảng giữa các lần gửi. Với nguồn đều, mỗi khoảng có cùng độ dài $1/\lambda$ và phương sai bằng 0. Khi $\lambda=2$ yêu cầu/s, khoảng đến trung bình của cả hai nguồn là $0{,}5\,\mathrm{s}$. Chỉ nguồn đều có mọi khoảng bằng đúng giá trị trung bình. Phân phối đều (*uniform*) ở slide 25 là một phân phối ngẫu nhiên trên một đoạn. [Chương 2, slide 25, 42–45](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=42)

$$
\begin{aligned}
T &= t_i-t_{i-1},\\
P(T\le t) &= 1-e^{-\lambda t}
             &&\text{(Poisson)},\\
E(T) &= \frac{1}{\lambda}
        &&\text{(Poisson)},\\
T &= \frac{1}{\lambda}
     &&\text{(D)}.
\end{aligned}
$$

**Gộp và tách luồng.** Nếu có $n$ nguồn Poisson độc lập với tốc độ lần lượt là $\lambda_i$, luồng gộp có tốc độ bằng tổng các tốc độ. Khi mỗi lượt trong một nguồn Poisson được phân loại độc lập vào nhóm $i$ với xác suất $p_i$, luồng của nhóm đó có tốc độ $\lambda p_i$. Do vậy một nguồn Poisson tổng hợp có thể đại diện cho nhiều người dùng. Chương trình thực tế tạo một ứng dụng phát. [Chương 2, slide 46–48](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=46)

$$
\begin{aligned}
\lambda &= \sum_{i=1}^{n}\lambda_i,\\
\lambda_i &= \lambda p_i.
\end{aligned}
$$

### 1.3 Hệ phục vụ, ký hiệu Kendall và trạng thái ổn định

Hệ phục vụ có nguồn yêu cầu, nơi chờ và nơi xử lý. **Worker** là một vị trí xử lý có thể nhận một yêu cầu tại một thời điểm, tương ứng một lõi CPU trong Bài 3.3. Một node server có $c$ worker và xử lý đồng thời tối đa $c$ yêu cầu. **FIFO** (*First In, First Out*), còn gọi là **FCFS**, ưu tiên **bắt đầu** phục vụ yêu cầu đến trước. Với phục vụ mũ, hai yêu cầu ở hai worker có thể hoàn tất khác thứ tự bắt đầu. Với thời gian phục vụ cố định bằng nhau, việc bắt đầu trước cũng hoàn tất trước. [Chương 3, slide 4–7, 44, 93](../Lecturer/03-Queueing%20Theory.pdf#page=6)

$$
A/B/C/S/R/D
$$

Đây là ký hiệu Kendall ở slide 6. Slide 7 dùng $c$ cho giá trị số worker. $A$ là quy luật khoảng đến, $B$ là quy luật thời gian phục vụ, $S$ là sức chứa toàn hệ kể cả yêu cầu đang phục vụ, $R$ là số nguồn phát yêu cầu và $D$ ở vị trí cuối là kỷ luật phục vụ. $D$ ở **vị trí quy luật đến hoặc phục vụ** có nghĩa là xác định (*deterministic*). Trong đồ án, hàng ứng dụng không có giới hạn chỗ chờ nên $Q=\infty$ và sức chứa toàn hệ $S=\infty$.

| Mô hình | Khoảng giữa hai lượt đến | Thời gian phục vụ của một yêu cầu | Tổ chức phục vụ |
|---|---|---|---|
| M/M/c/∞ | Mũ, tốc độ $\lambda$, sinh luồng Poisson | Mũ, tốc độ $\mu$ | Một FIFO chung, $c$ worker |
| D/M/c/∞ | Cố định bằng $1/\lambda$ | Mũ, tốc độ $\mu$ | Cùng FIFO, cùng $c$ |
| M/D/c/∞ | Mũ, tốc độ $\lambda$, sinh luồng Poisson | Cố định bằng $1/\mu$ | Cùng FIFO, cùng $c$ |

M/M/c và D/M/c đều thuộc họ GI/M/c vì chúng có thời gian phục vụ mũ. M/D/c thuộc họ M/G/c với thời gian phục vụ xác định. Trong phần còn lại, khi viết tắt M/M/c, D/M/c hoặc M/D/c, báo cáo vẫn ngầm hiểu sức chứa vô hạn và một FIFO chung.

| Ký hiệu trong bài giảng | Ý nghĩa | Ví dụ gốc |
|---|---|---|
| $\lambda$ | Tốc độ đến của toàn hệ | 120 yêu cầu/phút |
| $\mu$ | Tốc độ phục vụ của **một** worker khi bận | 40 yêu cầu/phút/worker |
| $c$ | Số worker | 4 |
| $c\mu$ | Tốc độ hoàn tất danh định khi tất cả worker đều bận | 160 yêu cầu/phút |
| $a$ | Tải dâng tính bằng Erlang, bằng số worker bận trung bình trong hệ ổn định không mất yêu cầu | 3 Erlang |
| $\rho$ | Tải trên năng lực tổng, bằng tỷ phần năng lực worker dùng trung bình trong hệ ổn định | 0,75 |
| $c\mu-\lambda$ | Năng lực dư theo tốc độ | 40 yêu cầu/phút |

$$
\begin{aligned}
a &= \frac{\lambda}{\mu},\\
\rho &= \frac{\lambda}{c\mu}
      = \frac{a}{c},\\
0<\rho<1
    &\quad\Longleftrightarrow\quad
       0<\lambda<c\mu
       \qquad (c>0,\ \mu>0).
\end{aligned}
$$

**Ổn định** cho phép dùng các chỉ tiêu dài hạn, dù số yêu cầu tại từng thời điểm vẫn thay đổi. Với hàng vô hạn, các công thức trạng thái ổn định trong đồ án áp dụng khi $\rho<1$. Hàng hữu hạn M/M/c/c (Erlang B) chặn yêu cầu mới khi đầy và dùng $P_B$ để chỉ xác suất bị từ chối. Hàng M/M/c/∞ đưa yêu cầu vào FIFO khi mọi worker bận và dùng $p(t_q>0)$ để chỉ xác suất phải chờ. [Chương 3, slide 6–10, 19, 44, 48, 52–60](../Lecturer/03-Queueing%20Theory.pdf#page=44)

### 1.4 Bảo toàn, thời gian và định luật Little

Ký hiệu Chương 3 phân biệt **trạng thái tại thời điểm $t$** với số trung bình dài hạn. $N(t)$ là số yêu cầu trong hệ, $N_q(t)$ là số đang chờ, $N_s(t)$ là số đang được phục vụ. Slide 49 viết $N_S$ cho giá trị trung bình mà slide 15 viết là $N_s$. Báo cáo dùng $N_s$ nhất quán. [Chương 3, slide 9, 15, 49](../Lecturer/03-Queueing%20Theory.pdf#page=9)

$$
\begin{aligned}
N(t) &= N_q(t)+N_s(t),\\
N_s(t) &= \min\!\left\{N(t),c\right\},\\
N_q(t) &= \max\!\left\{N(t)-c,0\right\}.
\end{aligned}
$$

Với yêu cầu thứ $i$, $t_{\mathrm{arr},i}$, $t_{\mathrm{start},i}$ và $t_{\mathrm{end},i}$ là lần lượt các mốc nhận, bắt đầu và hoàn tất ở ứng dụng. Viết $t_{q,i}$ cho thời gian chờ của yêu cầu này theo cách dùng chữ thường $t_q$ ở slide 31 và 48. Viết $t_{s,i}$ cho thời gian phục vụ của yêu cầu, $T_i$ cho tổng thời gian lưu của nó theo slide 13. Các chữ hoa $T_q$, $T_s$ và $T$ dùng cho ba giá trị trung bình tương ứng. [Chương 3, slide 9, 13, 31, 48–50](../Lecturer/03-Queueing%20Theory.pdf#page=9)

$$
\begin{aligned}
t_{q,i} &= t_{\mathrm{start},i}-t_{\mathrm{arr},i},\\
t_{s,i} &= t_{\mathrm{end},i}-t_{\mathrm{start},i},\\
T_i &= t_{\mathrm{end},i}-t_{\mathrm{arr},i}\\
    &= t_{q,i}+t_{s,i}.
\end{aligned}
$$

Ở slide 13, $A(t)$ đếm lượt vào tích lũy và $S(t)$ đếm lượt đã phục vụ xong. $S(t)$ là quá trình đếm, còn $S$ trong ký hiệu Kendall là sức chứa. Trên cửa sổ đo của chương trình, $\Delta A$ và $\Delta S$ đếm số sự kiện sau mốc mở cho tới mốc đóng theo thứ tự sự kiện ns-3. $N(t_0)$ và $N(t_1)$ là trạng thái server chụp tại hai biên. Một lượt vào làm $N$ tăng một, một lượt hoàn tất làm $N$ giảm một. Dòng đầu bên dưới viết cho hệ bắt đầu rỗng. [Chương 3, slide 8–16](../Lecturer/03-Queueing%20Theory.pdf#page=8)

$$
\begin{aligned}
N(t) &= A(t)-S(t),\\
\Delta A &= A(t_1)-A(t_0),\\
\Delta S &= S(t_1)-S(t_0),\\
N(t_1)-N(t_0) &= \Delta A-\Delta S.
\end{aligned}
$$

**Định luật Little.** Gọi $N$, $N_q$, $N_s$ là các số yêu cầu trung bình theo thời gian. $T$, $T_q$, $T_s$ là các thời gian trung bình theo yêu cầu. Một yêu cầu ở trong hệ 3 giây đóng góp 3 yêu cầu·giây vào diện tích dưới đường $N(t)$. Khi lấy diện tích chia cho thời gian quan sát dài, thu được số yêu cầu trung bình. Mỗi vùng phải dùng tốc độ đi qua đúng vùng đó. Ở trạng thái ổn định của cả ba mô hình trong đồ án, mỗi yêu cầu đến đều được phục vụ. [Chương 3, slide 11–16, 49](../Lecturer/03-Queueing%20Theory.pdf#page=11) · [Kulkarni, §7.2.4, Định lý 7.5](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=314)

$$
\begin{aligned}
N &= \lambda T,\\
N_q &= \lambda T_q,\\
N_s &= \lambda T_s,\\[2pt]
N &= N_q+N_s,\\
T &= T_q+T_s,\\
T_s &= \frac{1}{\mu},\\
N_s &= \frac{\lambda}{\mu}=a=c\rho.
\end{aligned}
$$

Ở slide 15, biểu thức $N_s=\rho$ phù hợp trường hợp một worker. Với $c$ worker, slide 49 cho giá trị $N_s=c\rho=a$, theo quy ước về tải trên mỗi worker ở slide 44.

### 1.5 M/M/c và công thức Erlang C

**Tính Markov** nghĩa là trạng thái hiện tại cung cấp đủ thông tin để mô tả quy luật chuyển trạng thái tương lai. Gọi $i$ là số yêu cầu trong hệ. Với M/M/c, khoảng đến và thời gian phục vụ đều mũ. Mỗi lần đến chuyển $i$ sang $i+1$ với tốc độ $\lambda$. Mỗi lần hoàn tất chuyển $i$ sang $i-1$ với tốc độ $\min(i,c)\mu$. Đó là tốc độ tổng của $\min(i,c)$ worker đang bận. Mỗi bước chỉ tăng hoặc giảm một đơn vị, nên đây là **quá trình sinh–tử**. Gọi $p_i$ là xác suất trạng thái $i$ tại một thời điểm ở trạng thái ổn định. [Chương 3, slide 34–35, 44–47](../Lecturer/03-Queueing%20Theory.pdf#page=44)

$$
\begin{aligned}
\lambda p_{i-1} &= \min(i,c)\mu\,p_i,
                  \qquad i\ge1,\\
\sum_{i=0}^{\infty}p_i&=1.
\end{aligned}
$$

Từ cân bằng liên tiếp, các trạng thái trước $c$ có mẫu số $i!$. Từ trạng thái $c$ trở lên, tốc độ hoàn tất luôn là $c\mu$, nên mỗi bước chỉ nhân thêm $\rho$. Vì vậy nhánh $i\ge c$ dùng hệ số tại trạng thái $c$ là $a^c/c!$. Dòng dưới của (3.77) trên slide 47 có lỗi in ở hệ số. Biểu thức ở đây suy từ cân bằng sinh–tử và khớp công thức chuẩn hóa (3.76), Erlang C (3.79) và mã nguồn. [Chương 3, slide 46–48](../Lecturer/03-Queueing%20Theory.pdf#page=46)

$$
p_i =
\begin{cases}
\dfrac{a^i}{i!}\,p_0,
  & 0\le i<c,\\[7pt]
\dfrac{a^c}{c!}\,\rho^{\,i-c}p_0,
  & i\ge c.
\end{cases}
$$

$$
\begin{aligned}
p_0
 &= \left[
       \sum_{i=0}^{c-1}\frac{a^i}{i!}
       +\frac{a^c}{c!}\sum_{j=0}^{\infty}\rho^j
    \right]^{-1}\\[3pt]
 &= \left[
       \sum_{i=0}^{c-1}\frac{a^i}{i!}
       +\frac{a^c}{c!(1-\rho)}
    \right]^{-1},
    \qquad \rho<1.
\end{aligned}
$$

**PASTA** (*Poisson Arrivals See Time Averages*) nói rằng một lượt đến Poisson quan sát trạng thái ngay trước khi vào với phân bố giống phân bố theo thời gian. Một yêu cầu mới phải chờ nếu thấy cả $c$ worker đều bận. Khi hệ đang có đúng $c$ yêu cầu, hàng FIFO có thể trống và lượt vừa đến vẫn phải đợi. Trong công thức dưới đây, $C(c,a)$ là tên hàm Erlang C và $c$ là số worker. [Chương 3, slide 48, (3.78)–(3.80)](../Lecturer/03-Queueing%20Theory.pdf#page=48) · [Kulkarni, §7.2.3, Ví dụ 7.4](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=311)

$$
\begin{aligned}
C(c,a)
 &= p(t_q>0)\\
 &= \sum_{i=c}^{\infty}p_i\\
 &= 1-\sum_{i=0}^{c-1}p_i\\[4pt]
 &= \frac{\dfrac{a^c}{c!(1-\rho)}}
         {\displaystyle
          \sum_{i=0}^{c-1}\frac{a^i}{i!}
          +\frac{a^c}{c!(1-\rho)}},\\[5pt]
p(t_q=0) &= 1-C(c,a).
\end{aligned}
$$

Slide 49–50 dùng $t_q$ cho thời gian chờ của một yêu cầu và $T_q$ cho trung bình, tính cả các yêu cầu có thời gian chờ bằng 0. Trong nhóm thực sự chờ, $t_q$ có phân phối mũ tốc độ $c\mu-\lambda$. Công thức dưới đây viết cả phân phối và các chỉ tiêu trung bình theo thứ tự của bài giảng. [Chương 3, slide 49–50, (3.81)–(3.86)](../Lecturer/03-Queueing%20Theory.pdf#page=49)

$$
\begin{aligned}
N_q
 &= \sum_{i=c}^{\infty}(i-c)p_i\\
 &= \frac{\rho}{1-\rho}\,C(c,a),\\
N_s &= c\rho=a,\\
N &= N_q+N_s\\
  &= a+\frac{\rho}{1-\rho}\,C(c,a).
\end{aligned}
$$

$$
\begin{aligned}
p(t_q\le t)
 &= 1-C(c,a)e^{-\mu(c-a)t},
    \qquad t\ge0,\\
T_q
 &= \frac{N_q}{\lambda}\\
 &= \frac{C(c,a)}{c\mu(1-\rho)}\\
 &= \frac{C(c,a)}{c\mu-\lambda},\\
T_s &= \frac{1}{\mu},\\
T &= T_q+T_s\\
  &= \frac{1}{\mu}+\frac{C(c,a)}{c\mu(1-\rho)}.
\end{aligned}
$$

Với một worker, các biểu thức rút gọn về công thức M/M/1/∞ của bài giảng. [Chương 3, slide 26–31](../Lecturer/03-Queueing%20Theory.pdf#page=26)

$$
\begin{aligned}
p(t_q>0)&=\rho,\\
N_q&=\frac{\rho^2}{1-\rho},\\
T_q&=\frac{1}{\mu}\,\frac{\rho}{1-\rho},\\
T&=\frac{1}{\mu}\,\frac{1}{1-\rho}.
\end{aligned}
$$

### 1.6 D/M/c và xích Markov tại thời điểm đến

Trong D/M/c, khoảng giữa hai lượt đến bằng $h=1/\lambda$. Biết riêng $N(t)$ ở một thời điểm bất kỳ chưa cho biết còn bao lâu tới lượt sau. Mô hình quan sát **ngay trước mỗi lượt đến**. Theo Kulkarni §7.6.2, $X_n^*$ là số yêu cầu mà lượt đến thứ $n$ nhìn thấy, chưa tính chính nó. $\pi_j^*$ là xác suất dài hạn mà lượt đến thấy đúng $j$ yêu cầu. Nhờ khoảng đến i.i.d. và thời gian phục vụ có tính không nhớ, dãy $X_n^*$ là một xích Markov rời rạc. Kulkarni chứng minh cho G/M/1. Đồ án mở rộng cách dựng sang $c$ worker bằng tốc độ hoàn tất $\min(j,c)\mu$. [Kulkarni, §7.6.2, (7.38)–(7.41)](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=340)

**Xác suất chuyển.** Nếu lượt hiện tại thấy $j$ yêu cầu, sau khi nó vào, số yêu cầu trong hệ tăng lên $j+1$. Giữa hai lượt đến chỉ có hoàn tất. Gọi $Q_{\mathrm d}$ là ma trận sinh của quá trình chỉ-tử, dành riêng chữ $Q$ cho bộ đệm của hệ theo bài giảng. $d_j$ là tốc độ hoàn tất tại trạng thái $j$. $M$ là ma trận xác suất chuyển trong khoảng giữa hai lượt đến và $P_{jk}$ là xác suất lượt sau thấy $k$ khi lượt hiện tại thấy $j$.

$$
\begin{aligned}
d_j &= \min(j,c)\mu,\\
(Q_{\mathrm d})_{jk}
  &=\begin{cases}
      d_j, & k=j-1,\quad j\ge1,\\
      -d_j, & k=j,\\
      0, & j\ne k,\quad k\ne j-1,
    \end{cases}\\[2pt]
M &= \exp\!\left(hQ_{\mathrm d}\right)\\
  &= \exp\!\left(\frac{Q_{\mathrm d}}{\lambda}\right),\\
P_{jk} &= M_{j+1,k}.
\end{aligned}
$$

$\exp(hQ_{\mathrm d})$ là **hàm mũ ma trận**, được tính bằng `scipy.linalg.expm`. Phân bố dừng $\boldsymbol{\pi}^*$ giữ nguyên sau khi chuyển thêm một bước. Trong nhánh kiểm tra Poisson, khoảng đến $X$ có phân phối mũ và $I$ là ma trận đơn vị. Nhánh này phải thu lại Erlang C. [Mã tính xích nhúng](main.py)

$$
\begin{aligned}
\boldsymbol{\pi}^*P &= \boldsymbol{\pi}^*,\\
\sum_{j=0}^{\infty}\pi_j^* &= 1,\\[2pt]
M_{\mathrm{Poisson}}
  &= E\!\left[\exp\!\left(XQ_{\mathrm d}\right)\right]\\
  &= \lambda\left(\lambda I-Q_{\mathrm d}\right)^{-1}.
\end{aligned}
$$

**Thời gian chờ theo trạng thái.** Nếu $j<c$, yêu cầu mới bắt đầu ngay. Nếu $j\ge c$, nó phải đợi $j-c+1$ lần hoàn tất. Ví dụ, $c=4$ và $j=6$ nghĩa là có bốn yêu cầu đang chạy, hai yêu cầu đứng trước trong hàng và cần ba lần hoàn tất để đến lượt mới. Trong thời gian ấy, mọi worker đều bận nên thời gian trung bình giữa hai lần hoàn tất là $1/(c\mu)$.

$$
\begin{aligned}
p(t_q>0) &= \sum_{j=c}^{\infty}\pi_j^*,\\
T_q &= \sum_{j=c}^{\infty}
        \pi_j^*\,\frac{j-c+1}{c\mu}.
\end{aligned}
$$

**Tỷ số đuôi $\alpha$.** Kulkarni dùng $\alpha$ và biến đổi Laplace $\widetilde G(s)$ ở (7.41). Báo cáo giữ hai ký hiệu này. Biến Python và cột CSV cùng tên `sigma` lưu giá trị số của $\alpha$. Khi mọi worker đều bận, số lần hoàn tất tiềm năng $J$ trong khoảng dài $x$ có phân phối Poisson với tham số $c\mu x$. Trong phần đuôi dừng, xác suất giảm theo cấp số nhân. Từ cân bằng đuôi thu được các hệ thức dưới đây. $X$ là khoảng đến và $s$ có đơn vị nghịch đảo thời gian, vì số mũ $sX$ không có đơn vị. [Kulkarni, §7.6.2, (7.40)–(7.41)](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=341)

$$
\begin{aligned}
\pi_j^*
 &= \pi_{c-1}^*\,\alpha^{\,j-c+1},
    \qquad j\ge c-1,\\
\widetilde G(s) &= E\!\left(e^{-sX}\right),\\
\alpha
 &= E\!\left(\alpha^J\right)\\
 &= \widetilde G\!\left(c\mu(1-\alpha)\right),
    \qquad 0<\alpha<1.
\end{aligned}
$$

Với nguồn đều, thay $X=1/\lambda$. Với nguồn Poisson, khoảng đến mũ có biến đổi Laplace $\lambda/(\lambda+s)$. Từ hệ số đuôi cũng rút được dạng gọn cho $T_q$.

$$
\begin{aligned}
\widetilde G(s)
 &= e^{-s/\lambda}
       &&\text{(D)},\\
\alpha
 &= \exp\!\left(-\frac{1-\alpha}{\rho}\right)
       &&\text{(D)},\\[2pt]
\widetilde G(s)
 &= \frac{\lambda}{\lambda+s}
       &&\text{(Poisson)},\\
\alpha&=\rho
       &&\text{(Poisson)},\\[2pt]
T_q&=\frac{p(t_q>0)}{c\mu(1-\alpha)}.
\end{aligned}
$$

Nghiệm $\alpha=1$ làm đuôi không có tổng hữu hạn. `decay_rate()` đặt $t=1-\alpha$ và dùng `brentq` tìm nghiệm dương. $\alpha$ gần 1 tương ứng với đuôi giảm chậm. Mã giữ các trạng thái $0,\ldots,K$, chọn $K$ theo ngưỡng đuôi thiết kế $10^{-15}$, chặn bước gia nhập tại $K$ rồi kiểm tra xác suất ở trạng thái cuối. Bộ giải giới hạn chỉ số $K$ ở 4.000. Điều này cho xấp xỉ số của bài toán lý thuyết hàng vô hạn. FIFO C++ vẫn tiếp nhận mọi yêu cầu của lượt chạy.

Khi $c=1$, kết quả cho đúng trường hợp D/M/1. “Waiting time” trong Định lý 7.17 của Kulkarni bao gồm cả phục vụ và tương ứng với $T$ trong Chương 3. [Kulkarni, §7.6.2, Định lý 7.15–7.17](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=341)

$$
\begin{aligned}
\pi_j^* &= (1-\alpha)\alpha^j,\\
p(t_q>0) &= \alpha,\\
T_q &= \frac{\alpha}{\mu(1-\alpha)},\\
T &= T_q+T_s\\
  &= \frac{1}{\mu(1-\alpha)}.
\end{aligned}
$$

<a id="ly-thuyet-mdc"></a>

### 1.7 M/D/c/∞ với thời gian phục vụ cố định

#### 1.7.1 Thay đổi đúng một giả thiết của M/M/c

Giữ dòng đến Poisson tốc độ $\lambda$, FIFO chung, $c$ worker và cùng $\mu$. Gọi $S_i$ là thời gian phục vụ của yêu cầu $i$. Trong M/M/c, $S_i$ có phân phối mũ với trung bình $1/\mu$ và phương sai $1/\mu^2$. Trong M/D/c, mọi $S_i$ cùng bằng $D=1/\mu$ nên phương sai bằng 0. Chữ **D đứng ở vị trí thứ hai** chỉ thời gian phục vụ xác định. Trong D/M/c, chữ D đứng đầu và chỉ khoảng đến xác định.

Ở Bài 3.3, mỗi worker xử lý một yêu cầu trong đúng 1,5 giây với M/D/4. Các worker bắt đầu vào những thời điểm khác nhau. Nếu cả bốn bận, yêu cầu mới chờ đến lúc một worker hoàn tất, có thể chỉ còn vài mili giây. Một gói đến giữa chừng không phải đợi tới mốc đồng hồ chung 1,5 giây tiếp theo.

**Vì sao cần cách tính khác Erlang C?** Xét hai hệ M/D/4 đều có bốn yêu cầu đang chạy và FIFO rỗng. Hệ thứ nhất có một worker sắp xong trong 0,01 s. Ở hệ thứ hai, cả bốn còn ít nhất 1 s. Hai hệ có cùng $N(t)=4$ nhưng một yêu cầu tới ngay lúc đó sẽ chờ rất khác nhau. Nếu chỉ biết số yêu cầu, ta chưa đủ thông tin để dùng tốc độ hoàn tất tức thời $\min(N(t),c)\mu$ như với phục vụ mũ.

#### 1.7.2 Quan sát mỗi khoảng dài đúng một lần phục vụ

Đặt $X_n=N(nD)$ là **tổng số yêu cầu trong hệ** tại mốc quan sát, gồm cả yêu cầu chờ và yêu cầu đang chạy. Trong khoảng $(nD,(n+1)D]$, gọi $A_n$ là số lượt đến mới. Vì nguồn Poisson có các số đếm độc lập trên những khoảng rời nhau,

$$
A_n\sim\operatorname{Poisson}(\lambda D)
       =\operatorname{Poisson}(a),\qquad a=\lambda/\mu.
$$

Từ một mốc quan sát đến mốc kế tiếp, có thể đếm trực tiếp.

1. Đang có $\min(X_n,c)$ yêu cầu chạy. Mỗi yêu cầu còn tối đa $D$ giây nên sẽ xong trong bước này.
2. Các yêu cầu vốn đứng chờ có thể bắt đầu khi worker rảnh. Vì bắt đầu sau đầu bước và cần đủ $D$ giây, chúng vẫn còn trong hệ ở cuối bước. Số này bằng $(X_n-c)^+$.
3. Cả $A_n$ yêu cầu mới cũng chưa thể hoàn tất trước cuối bước. Với dòng Poisson liên tục, xác suất một lượt đến trùng đúng một mốc cố định bằng 0.

Do đó, với $x^+=\max(x,0)$, ta có

$$
\boxed{X_{n+1}=(X_n-c)^++A_n.}
$$

Hệ thức này được trình bày trong luận án của [J. S. H. van Leeuwaarden, mục 2.1, công thức (2.1), trang 18](https://research.tue.nl/files/2250534/200511528.pdf#page=29). Tài liệu ký hiệu số kênh là $s$, ở đây là $c$. Dãy quan sát cách nhau $D$ tạo thành xích Markov vì bước tiếp theo chỉ cần biết $X_n$ và số đến mới độc lập. Bước $D$ dùng để **tính lý thuyết**. Trong ns-3, mỗi worker có lịch hoàn tất riêng tại `job.start + job.service`.

**Ví dụ với bốn worker.** Nếu $X_n=6$, có bốn yêu cầu chạy và hai yêu cầu chờ. Sau 1,5 giây, bốn yêu cầu ban đầu đã xong. Nếu trong khoảng đó có ba lượt đến thì $X_{n+1}=2+3=5$. Tại mốc mới có bốn yêu cầu chạy và một yêu cầu chờ. Hai yêu cầu cũ có thể đã chuyển từ FIFO vào worker, vì vậy không thể hiểu số 2 trong phép cộng là độ dài FIFO cuối bước.

#### 1.7.3 Từ xác suất chuyển đến bốn chỉ tiêu chính

Đặt $q_i=(i-c)^+$. Muốn đi từ trạng thái $i$ sang $j$ cần đúng $j-q_i$ lượt đến. Mỗi hàng của ma trận $P$ là phân phối Poisson dịch sang phải $q_i$ vị trí.

$$
P_{ij}=\Pr(X_{n+1}=j\mid X_n=i)=
\begin{cases}
0, & j<q_i,\\[3pt]
e^{-a}\dfrac{a^{j-q_i}}{(j-q_i)!}, & j\ge q_i .
\end{cases}
$$

Ví dụ trên có $a=3$, $q_6=2$, nên $P_{6,5}=\Pr(A_n=3)=e^{-3}3^3/3!\approx0{,}22404$. Các hàng $i=0,\ldots,c$ giống nhau vì mọi yêu cầu đang có khi đó đều được phục vụ xong trong một bước.

Với $\lambda<c\mu$, tìm phân bố dừng $\boldsymbol{\pi}$ bằng $\boldsymbol{\pi}P=\boldsymbol{\pi}$ và $\sum_j\pi_j=1$. Khi hệ ở trạng thái dừng, lấy mẫu tại các mốc thời gian cố định cho cùng phân bố biên của $N(t)$ như tại một thời điểm bất kỳ. Nhờ **PASTA**, một lượt đến Poisson thấy phân bố này ngay trước khi vào. Từ đó,

$$
\begin{aligned}
p(t_q>0)&=\sum_{j=c}^{\infty}\pi_j, &
N_q&=\sum_{j=c+1}^{\infty}(j-c)\pi_j,\\
T_q&=\frac{N_q}{\lambda}, &
T&=T_q+\frac{1}{\mu}.
\end{aligned}
$$

**Vì sao hai tổng bắt đầu khác nhau?** Ở $j=c$ vẫn chưa có người trong FIFO, nên số đang chờ bằng 0. Nhưng cả $c$ worker đều bận, nên người vừa đến phải chờ. Đây là lý do $p(t_q>0)$ tính cả $\pi_c$, còn $N_q$ chỉ có đóng góp từ $j>c$.

| Mô hình | Mốc quan sát | Cách tìm xác suất phải chờ | Cách tìm $T_q$ |
|---|---|---|---|
| M/M/c | Trạng thái liên tục, thời gian phục vụ không nhớ | Erlang C và PASTA | $C(c,a)/(c\mu-\lambda)$ |
| D/M/c | Ngay trước lượt đến kế tiếp | Cộng xác suất $\pi_j^*$ tại $j\ge c$ của xích theo lượt đến | Đếm số lần hoàn tất cần đợi, theo §1.6 |
| M/D/c | Mỗi $D=1/\mu$ giây | Cộng xác suất $\pi_j$ tại $j\ge c$ và dùng PASTA | Tính $N_q$ theo trạng thái rồi dùng Little |

#### 1.7.4 Cách tính số và kiểm tra kết quả

Trong [`mdc_metrics()`](lab/theory.py#L158), mã chỉ lưu các trạng thái từ 0 đến $K$. Quy tắc chọn mức cắt với $\varepsilon=10^{-15}$ là

$$
k=\left\lceil\frac{-\ln\varepsilon}{2(1-\rho)}\right\rceil,\qquad K=c+k.
$$

Số $k$ dành cho phần chờ, còn $c$ là số chỗ đang phục vụ. Quy tắc này chọn $k$ sao cho cận đuôi $\exp[-2(1-\rho)k]$ không vượt $\varepsilon$. Ở $c=4,\rho=0{,}75$, ta có $k=70$, $K=74$, tức ma trận $75\times75$. Cột cuối nhận toàn bộ xác suất chuyển đến trạng thái từ $K$ trở lên bằng `poisson.sf(K - q_i - 1, a)`. Như vậy tổng xác suất mỗi hàng vẫn bằng 1.

Hàm [`stationary_distribution()`](lab/theory.py#L92) thay một phương trình cân bằng bằng điều kiện tổng xác suất bằng 1 rồi giải hệ tuyến tính. Bộ giải báo lỗi nếu $K>4.000$ hoặc khối lượng ở trạng thái cuối vượt $10^{-12}$. Đây là **nghiệm số của mô hình hàng vô hạn**. Ngưỡng đuôi không phải cam kết sai số của mọi chỉ tiêu bằng $10^{-15}$. Trong mô phỏng, FIFO vẫn nhận mọi yêu cầu dù số chờ vượt $k$.

**Kiểm tra bằng trường hợp một worker.** [Chương 3, slide 62–67](../Lecturer/03-Queueing%20Theory.pdf#page=62) cho công thức M/G/1. Thay phương sai phục vụ $\delta_s^2=0$ cho M/D/1, còn M/M/1 có $\delta_s^2=1/\mu^2$.

$$
\begin{aligned}
T_q^{M/G/1} &= \frac{\rho+\lambda\mu\delta_s^2}{2\mu(1-\rho)},\\
T_q^{M/D/1} &= \frac{\rho}{2\mu(1-\rho)}
             =\tfrac12 T_q^{M/M/1},\qquad p(t_q>0)=\rho.
\end{aligned}
$$

Ở $c=1,\rho=0{,}75,\mu=2/3$ yêu cầu/s, hai thời gian chờ là 2,25 s và 4,50 s. [Bảng đối chiếu M/D/1](results/summary.md) cho thấy xích khớp công thức ở cả tám mức tải. **Không áp dụng quy tắc chia đôi cho nhiều worker.** Ở Bài 3.3, một nửa thời gian chờ M/M/4 bằng 0,382075 s, trong khi xích M/D/4 cho 0,400442 s. Độ lệch khoảng 18,37 ms cho thấy vì sao phải giải riêng M/D/4.

**Kiểm tra độ nhạy với mức cắt.** Một phép thử riêng giữ nguyên 45 điểm M/D/c, giảm `TAIL_TOLERANCE` từ $10^{-15}$ xuống $10^{-30}$ trong một phiên Python tạm và tính lại. Chênh lệch tuyệt đối lớn nhất của $T_q$ giữa hai lần giải nhỏ hơn $3\times10^{-13}$ s. Tại bốn worker, tải 95%, hai kết quả đều là 3,367026 s khi làm tròn sáu chữ số. Việc tăng số trạng thái không giải thích được sai khác khoảng 0,339 s giữa lý thuyết và mô phỏng tại điểm này. Các tệp kết quả của pipeline vẫn dùng ngưỡng mặc định $10^{-15}$.

### 1.8 Trễ mạng và giới hạn của mô hình

**Trễ truyền gói.** Theo slide 83, $L$ là chiều dài gói tính theo bit, $l$ là chiều dài vật lý, $v_c$ là vận tốc lan truyền và $C$ là tốc độ bit của liên kết. Trong nhóm ký hiệu này, $t_s$ là trễ truyền hết các bit của gói, $t_p$ là trễ lan truyền và $t_q$ là trễ chờ của gói ở một chặng. $t_s$ trong nhóm công thức trễ mạng được xét riêng với thời gian phục vụ ứng dụng $T_s$ ở các mục hàng đợi. Với $n$ chặng store-and-forward, dấu $i$ chỉ chặng thứ $i$. Đồ án dùng một chặng nhanh để quan sát riêng hàng đợi ứng dụng. [Chương 3, slide 68, 83–86, (3.124)](../Lecturer/03-Queueing%20Theory.pdf#page=83)

$$
\begin{aligned}
t_p &= \frac{l}{v_c},\\
t_s &= \frac{L}{C},\\
d_{e2e}
    &= \sum_{i=1}^{n}
        \bigl(t_{p_i}+t_{s_i}+t_{q_i}\bigr).
\end{aligned}
$$

**Mạng hàng đợi.** Nếu có nhiều hàng nối tiếp hoặc có nhánh, đầu ra từ hàng $j$ có thể thành đầu vào hàng $i$. $\gamma_i$ là tốc độ đến từ bên ngoài, $\lambda_i$ là tổng tốc độ đến node $i$, $r_{ji}$ là xác suất yêu cầu rời $j$ chuyển tới $i$. Slide cũng nêu tính chất khoảng giữa hai lần rời liên tiếp của M/M/c ổn định với nguồn đến Poisson. Trong đồ án, yêu cầu kết thúc tại ứng dụng server, nên phần đánh giá chỉ cần một hệ phục vụ. [Chương 3, slide 69–81](../Lecturer/03-Queueing%20Theory.pdf#page=69)

$$
\lambda_i
 = \gamma_i+\sum_{j=1}^{k}\lambda_j r_{ji},
 \qquad i=1,\ldots,k.
$$

<a id="pipeline"></a>

## 2. Pipeline mô phỏng và cách đo

### 2.1 Luồng công việc tổng thể

```text
config.py → scenarios() → 135 cấu hình thuộc hai thí nghiệm
   ├── analytical_point() → analytical/{MMc,DMc,MDc}.csv
   └── simulate_once() → ns-3.41 → raw/replications.csv
                                  → simulation/{MMc,DMc,MDc}.csv
                                  → raw/run_info.json
Ba cặp bảng + dữ liệu gốc → run_validation() → summary.md và mục validation
                         → make_all_figures() → 12 hình PNG
Ba lần chạy minh họa độc lập → animation/{poisson,constant,mdc}.xml
```

Hai mô hình dùng cùng nguồn Poisson. Vì vậy bước chọn lý thuyết và đọc CSV phải phân biệt **cả quá trình đến và thời gian phục vụ**.

| Mô hình | `model` và đuôi `point_id` | `arrival_model` | `service_model` | Hàm lý thuyết | Tên CSV |
|---|---|---|---|---|---|
| M/M/c | `poisson` | `poisson` | `exponential` | `mmc_metrics()` | `MMc.csv` |
| D/M/c | `constant` | `constant` | `exponential` | `dmc_metrics()` | `DMc.csv` |
| M/D/c | `mdc` | `poisson` | `deterministic` | `mdc_metrics()` | `MDc.csv` |

Chẳng hạn, lọc `arrival_model=poisson` sẽ lấy cả M/M/c và M/D/c. Muốn lấy đúng M/D/c, lọc `model=mdc`. Hai tên cũ `poisson` và `constant` được giữ trong ID để các lượt chạy trước vẫn dùng đúng dãy số ngẫu nhiên.

| Bước | Chương trình thực hiện | Kết quả có thể kiểm tra |
|---|---|---|
| Tạo điểm | [`scenarios()`](lab/experiment.py#L165) duyệt cặp phân phối, lưới và điều kiện $\lambda<c\mu$. | Mỗi mô hình có 40 điểm theo tải và 5 điểm theo worker. |
| Tính lý thuyết | [`analytical_point()`](lab/theory.py#L195) chọn một trong ba hàm trên. `metrics_from_wait()` tính các chỉ tiêu còn lại. | Ba bảng trong [`analytical/`](results/analytical/) với chín chỉ tiêu. Riêng D/M/c có thêm tham số `sigma`. |
| Mô phỏng | Python gọi chương trình C++ ns-3.41 riêng cho từng lần lặp. Mỗi yêu cầu đi qua ứng dụng phát, UDP, liên kết, rồi FIFO ở server. | [1.890 dòng thô](results/raw/replications.csv), mỗi dòng một lần chạy. |
| Tổng hợp | `summarize_replications()` ghép các lần chạy cùng `point_id` và tính khoảng tin cậy (KTC) 95% theo phân phối Student-t. | Ba bảng [`simulation/`](results/simulation/) và [thông tin lần chạy](results/raw/run_info.json). |
| Kiểm chứng | Tính lại chín chỉ tiêu lý thuyết của từng mô hình cùng `sigma` của D/M/c từ tham số đã lưu. Kiểm tra số đếm, seed và thống kê từ từng lượt, rồi ghép theo thí nghiệm và bộ $(c,\lambda,\mu)$. | [Báo cáo tự động](results/summary.md) và mục `validation` trong JSON. |
| Trình bày | Matplotlib đọc lại các bảng. NetAnim dùng ba lượt ngắn riêng. | [12 đồ thị](results/figures/) và [3 tệp XML](results/animation/). |

### 2.2 Hai thí nghiệm trả lời hai câu hỏi

| Thí nghiệm | Giữ cố định | Biến thay đổi | Cách đọc |
|---|---|---|---|
| `load_sweep` | $\mu=40$ yêu cầu/phút/worker | Năm giá trị $c$ và tám mức $\rho$ theo lưới bên dưới | Theo **một giá trị $c$**, tăng $\rho$ nghĩa là tăng nhu cầu. So các $c$ tại cùng $\rho$, $\lambda$ cũng thay đổi. |
| `server_sweep` | $\lambda=120$ yêu cầu/phút và $\mu=40$ yêu cầu/phút/worker | $c$ từ 4 đến 8 | Giữ nguyên nhu cầu đầu vào để xem tác động của bổ sung worker. |

$$
\begin{aligned}
c&\in\{1,2,4,6,8\},\\
\rho&\in\{0{,}20;\,0{,}40;\,0{,}50;\,0{,}60;\\
    &\qquad 0{,}75;\,0{,}80;\,0{,}90;\,0{,}95\},\\
\lambda&=\rho c\mu,\\[3pt]
c&\in\{4,5,6,7,8\},\\
\rho&=\frac{\lambda}{c\mu}\\
    &=\frac{3}{c}.
\end{aligned}
$$

Mỗi tổ hợp $(c,\lambda,\mu)$ được chạy cho cả ba mô hình. Lưới tải có $5\times8\times3=120$ cấu hình. Lưới worker có $5\times3=15$ cấu hình. Tổng là 135 cấu hình, tương ứng 45 điểm cho mỗi mô hình. Ở cùng $\lambda,\mu,c$, hai thí nghiệm có thể cho trung bình khác nhau do `point_id` và số run khác nhau. [Mục 3.3](#kiem-chung) đối chiếu cụ thể tại $c=4,\rho=0{,}75$.

M/M/c và D/M/c chạy **5 lượt mỗi cấu hình**, M/D/c chạy **32 lượt mỗi cấu hình**. Mỗi lượt xử lý 5.000 yêu cầu khởi động rồi đo 100.000 yêu cầu. Toàn bộ thí nghiệm có **1.890 lượt, 189.000.000 yêu cầu đo và 198.450.000 gói kể cả khởi động**. KTC tại từng điểm dùng 5 hoặc 32 số đo độc lập tùy mô hình. Các yêu cầu trong cùng một lần chạy có thể tương quan do chia sẻ trạng thái hàng.

### 2.3 Một yêu cầu đi qua ns-3 như thế nào?

```text
Node 0: RequestSource
  → socket UDP → thiết bị P2P → link 1 Gbit/s, lan truyền 1 µs → thiết bị P2P
  → IPv4 + socket UDP cổng 9000 tại node 1: QueueServer
  → có slot rảnh: bắt đầu phục vụ
  → hết slot: vào cuối FIFO
  → worker hoàn tất: giải phóng slot, nhận yêu cầu đầu FIFO nếu có
```

**UDP** chuyển datagram tới ứng dụng thông qua địa chỉ IP và cổng. Cổng là số để hệ thống xác định ứng dụng nhận, còn địa chỉ IP xác định giao diện mạng đích. Hai giao diện thuộc mạng con `10.1.1.0/24`. Mỗi yêu cầu mang 64 byte payload. Header giao thức và cách thiết bị lập lịch truyền cũng có thể đóng góp vào trễ mạng. Một “worker” ở đây là một slot trong ứng dụng, mô phỏng bằng bộ đếm số worker bận và sự kiện hoàn tất. Thời gian đáp ứng $T$ kết thúc ở lúc server xử lý xong. Mô hình chỉ gửi gói chiều client → server, nên $T$ không đại diện cho RTT hay thời gian người dùng nhận phản hồi từ máy chủ.

ns-3 là **mô phỏng sự kiện rời rạc**. Đồng hồ mô phỏng đi tới mốc của sự kiện kế tiếp. `Simulator::Schedule(độ_trễ, hàm, …)` đăng ký hàm sẽ chạy sau một khoảng trong đồng hồ này. `Simulator::Now()` đọc thời gian hiện tại. Khi gói đến, socket gọi hàm `Receive` đã đăng ký. Khi khởi động một công việc, `StartJob` đăng ký `Complete` tại thời điểm hiện tại cộng với thời gian phục vụ của yêu cầu đó. Các lần phục vụ có thể chồng lấn trong **thời gian mô phỏng**. [ns-3.41, Events and Simulator](https://github.com/nsnam/ns-3-dev-git/blob/ns-3.41/doc/manual/source/events.rst)

Seed gốc mặc định là 2026. `make_seed()` suy ra **run number** từ seed gốc, ID cấu hình và chỉ số lần lặp. Trong C++, `SetSeed` chọn seed gốc, `SetRun` chọn substream của lượt, còn stream 0 dành cho khoảng đến ngẫu nhiên và stream 1 dành cho thời gian phục vụ. D/M/c dùng khoảng đến cố định $1/\lambda$ và lấy mẫu phục vụ mũ ở stream 1. M/D/c lấy mẫu khoảng đến ở stream 0 và dùng `ConstantRandomVariable` cho thời gian phục vụ $1/\mu$. Cùng cấu hình và bộ tham số RNG cho phép lặp lại kết quả. [ns-3.41, Random Variables](https://github.com/nsnam/ns-3-dev-git/blob/ns-3.41/doc/manual/source/random-variables.rst)

### 2.4 Khởi động, cửa sổ đo và xử lý hết hàng

Lúc bắt đầu, hàng trống và mọi worker rảnh. Nếu đo ngay, các yêu cầu đầu thường gặp hệ rảnh hơn bình thường. **Warmup** giúp giảm ảnh hưởng của trạng thái ban đầu. Các yêu cầu warmup vẫn được xử lý và có thể còn trong hệ khi cửa sổ đo mở.

```text
t = 0 ─── warmup ─── t₀ ├──── cửa sổ thời gian ────┤ t₁ ─── drain ─── hết
                         sau lượt warmup cuối         sau lượt đo cuối
                         nếu warmup = 0, t₀ = 0        đến server
```

- **Đo theo nhóm yêu cầu.** Các yêu cầu đứng sau warmup theo thứ tự nhận ở server tạo thành nhóm đo. Nhóm mặc định gồm 100.000 yêu cầu. Chờ, phục vụ và tổng thời gian trong hệ được tính đến khi từng yêu cầu thuộc nhóm hoàn tất, kể cả sau $t_1$.
- **Đo theo cửa sổ thời gian.** Ghi $N(t_0)$ ngay sau khi nhận lượt warmup cuối và $N(t_1)$ ngay sau khi nhận lượt đo cuối. Không có warmup thì cửa sổ bắt đầu lúc 0 với hệ rỗng. Độ dài cửa sổ $T_b$ được dùng để tính số yêu cầu chờ, worker bận trung bình và thông lượng. Số lượt hoàn tất trong cửa sổ có thể gồm yêu cầu thuộc warmup.
- **Drain** là tiếp tục xử lý các yêu cầu còn trong server sau khi nguồn gửi đủ gói. Tại $t_1$, số đo theo thời gian dừng. Đo độ trễ của nhóm tiếp tục cho đến khi nhóm hoàn tất.
- **Kiểm tra bảo toàn.** Đối chiếu lượt đến, lượt hoàn tất và chênh lệch số yêu cầu ở hai biên. Đây là phép kiểm tra số đếm. Các trung bình trong định luật Little có thể chênh nhẹ khi dùng cửa sổ hữu hạn và nhóm đo hữu hạn.

$$
\begin{aligned}
T_b &= t_1-t_0,\\
\Delta A &= A(t_1)-A(t_0),\\
\Delta S &= S(t_1)-S(t_0),\\
\Delta N &= N(t_1)-N(t_0),\\
\Delta A-\Delta S-\Delta N &= 0.
\end{aligned}
$$

Giữa hai sự kiện, số yêu cầu chờ và số worker bận không đổi. Gọi $B_q$ và $B_s$ là diện tích theo thời gian dưới hai đường trạng thái. Ví dụ, ba yêu cầu chờ trong hai giây, rồi một yêu cầu chờ trong một giây, cho diện tích hàng bằng 7 yêu cầu·giây và số yêu cầu chờ trung bình bằng $7/3$. `Integrate()` dùng cách này để lấy số đo trực tiếp. Dấu mũ trên ký hiệu, chẳng hạn $\widehat N_q$, chỉ giá trị ước lượng từ mô phỏng. Cách tính diện tích dựa trên lập luận của slide 13–14. [Chương 3, slide 13–14](../Lecturer/03-Queueing%20Theory.pdf#page=13)

$$
\begin{aligned}
B_q &= \int_{t_0}^{t_1}N_q(t)\,\mathrm{d}t,\\
B_s &= \int_{t_0}^{t_1}N_s(t)\,\mathrm{d}t,\\
\widehat N_q &= \frac{B_q}{T_b},\\
\widehat N_s &= \frac{B_s}{T_b}.
\end{aligned}
$$

### 2.5 Chín chỉ tiêu và hai cách lấy trung bình

| Cột CSV | Chỉ tiêu | Đơn vị |
|---|---|---|
| `wait_prob` | $p(t_q>0)$, xác suất phải chờ | Tỷ lệ, nhân 100 khi vẽ phần trăm |
| `avg_queue` | $N_q$, số yêu cầu chờ trung bình | Yêu cầu |
| `avg_wait_s` | $T_q$, thời gian chờ trung bình của mọi yêu cầu | Giây |
| `avg_response_s` | $T$, thời gian trung bình trong ứng dụng | Giây |
| `avg_system` | $N$, số yêu cầu trung bình trong FIFO hoặc đang phục vụ | Yêu cầu |
| `utilization` | $U$, tỷ phần năng lực worker đang dùng | Tỷ lệ |
| `throughput_rps` | $\lambda_{\mathrm{out}}$, số hoàn tất trung bình trong một giây | Yêu cầu/s |
| `avg_service_s` | $T_s$, thời gian phục vụ trung bình | Giây |
| `throughput_mbps` | $R_{\rm Mbps}$, thông lượng dữ liệu ứng dụng đã xử lý | Mbit/s (Mbps) |

Bốn dòng đầu là bốn chỉ tiêu chính trong `PRIMARY_METRICS`. Các bảng số liệu và hai hình so sánh theo tải và theo worker chứa cả chín chỉ tiêu. Công thức đổi từ yêu cầu/s sang Mbps nằm ở [§2.6](#throughput).

Gọi $n$ là số yêu cầu đo, $n_q$ là số yêu cầu đo phải chờ. Chỉ số $i$ chạy qua mọi yêu cầu của nhóm đo, gồm cả yêu cầu có $t_{q,i}=0$. $U$ là tỷ lệ sử dụng worker và $\lambda_{\mathrm{out}}$ là tốc độ hoàn tất. $\widehat \lambda_{\mathrm{out}}$ dùng số hoàn tất trong cửa sổ. Ở trạng thái ổn định, giá trị lý thuyết của thông lượng bằng tốc độ đến và giá trị lý thuyết của tỷ lệ bận bằng $\rho$.

$$
\begin{aligned}
\widehat p(t_q>0)
  &= \frac{n_q}{n},\\[3pt]
\widehat T_q
  &= \frac{1}{n}\sum_{i=1}^{n}t_{q,i},\\[3pt]
\widehat T_s
  &= \frac{1}{n}\sum_{i=1}^{n}t_{s,i},\\[3pt]
\widehat T
  &= \frac{1}{n}\sum_{i=1}^{n}T_i\\
  &= \widehat T_q+\widehat T_s.
\end{aligned}
$$

$$
\begin{aligned}
\widehat N
  &= \widehat N_q+\widehat N_s\\
  &= \frac{B_q+B_s}{T_b},\\
\widehat U
  &= \frac{\widehat N_s}{c}
   = \frac{B_s}{cT_b},\\
\widehat\lambda_{\mathrm{out}}
  &= \frac{\Delta S}{T_b},\\[2pt]
U &= \rho,\\
\lambda_{\mathrm{out}} &= \lambda.
\end{aligned}
$$

<a id="throughput"></a>

### 2.6 Throughput từ lượt hoàn tất đến Mbps

**Đang đo dữ liệu nào?** Mỗi yêu cầu hoàn tất ứng với một gói có $B=64$ byte dữ liệu UDP. Đồ án đo tốc độ **xử lý xong dữ liệu ứng dụng** ở server. Tiêu đề UDP, IP, lớp liên kết và các gói hoàn tất sau khi đóng cửa sổ không được cộng vào lượng bit này. Liên kết 1 Gbit/s là khả năng truyền của đường mạng. Giá trị ấy và năng lực phục vụ $c\mu$ trả lời hai câu hỏi khác với tốc độ xử lý thực tế.

| Đại lượng trong một lần chạy | Cột nguồn hoặc tham số | Ý nghĩa |
|---|---|---|
| $\Delta S$ | `departures_in_window` | Số yêu cầu hoàn tất khi cửa sổ còn mở |
| $T_b$ | `measurement_s` | Độ dài cửa sổ theo đồng hồ mô phỏng, đơn vị giây |
| $B$ | `REQUEST_BYTES` → `--requestBytes` | Số byte dữ liệu của một yêu cầu, mặc định 64 |
| $\widehat\lambda_{\rm out}$ | `throughput_rps` | Tốc độ hoàn tất, yêu cầu/s |
| $\widehat R_{\rm Mbps}$ | `throughput_mbps` | Thông lượng dữ liệu ứng dụng, triệu bit/s |

$$
\begin{aligned}
\widehat\lambda_{\rm out}&=\frac{\Delta S}{T_b},\\
\widehat R_{\rm Mbps}
 &=\frac{\Delta S\times B\times8}{T_b\times10^6}
 =\widehat\lambda_{\rm out}\frac{8B}{10^6}.
\end{aligned}
$$

Hệ số 8 đổi byte sang bit. Trong Mbps, tiền tố mega là $10^6$. Với 64 byte, **1 yêu cầu/s tương ứng 0,000512 Mbps**. Ở cấu hình này hai ô throughput chứa cùng thông tin dưới hai đơn vị, nên cả trung bình và độ rộng KTC thay đổi theo cùng hệ số.

**Lý thuyết.** Từ $\Delta S=\Delta A-\Delta N$, chia cho $T_b$ rồi xét cửa sổ đủ dài ở trạng thái ổn định. Khi hệ không mất yêu cầu, $\Delta N/T_b$ tiến về 0 và tốc độ hoàn tất tiến về $\lambda$. Nếu đầu vào tính bằng yêu cầu/phút, trước hết phải chia 60.

$$
R_{\rm Mbps}=\frac{120}{60}\frac{64\times8}{10^6}
           =0{,}001024\ \mathrm{Mbps}
           =1{,}024\ \mathrm{kbit/s}
           =1\,024\ \mathrm{bit/s}.
$$

Với bốn worker, công suất xử lý tương đương $4\times40=160$ yêu cầu/phút. Chỉ có 120 yêu cầu/phút đi vào nên mỗi giây ứng dụng xử lý trung bình 2 yêu cầu, dù khi bận hết nó có thể xử lý trung bình $160/60$ yêu cầu/s. Nếu nhân $c\mu$ với 512 bit, kết quả là công suất danh định khi bận hết, cao hơn thông lượng dài hạn tại điểm này.

**Đo trong ns-3.** [`Complete()`](mmc-queue.cc#L281) tăng `m_windowDepartures` khi một việc hoàn tất trong cửa sổ. [`PrintResult()`](mmc-queue.cc#L153) chia cho thời lượng rồi đổi sang Mbps. [`_verify_replications_match()`](lab/report.py#L253) tính lại cả hai cột từ số đếm và thời gian. Cuối cùng [`summarize_replications()`](lab/experiment.py#L324) lấy trung bình của **các tỷ số tính riêng**, mỗi lần chạy có trọng số như nhau.

**Ba cách đếm dễ nhầm.** `network_received` gồm cả 5.000 lượt khởi động. `cohort_completed` đếm đủ 100.000 yêu cầu đo, kể cả khi một số hoàn tất sau $t_1$. Chỉ `departures_in_window` khớp với thời lượng $t_1-t_0$. Trong [ví dụ M/D/4 ở §6.2](#dong-tho), ba con số lần lượt là 105.000, 100.000 và 99.996.

### 2.7 Sai số, mức giảm và khoảng tin cậy

**Thống kê giữa các lần lặp.** Với $R$ lần lặp, $x_r$ là số đo của lần $r$, $\bar{x}$ là trung bình, $s$ là độ lệch chuẩn mẫu và $\mathrm{SE}$ là sai số chuẩn của trung bình. $t^*$ là phân vị Student-t với $R-1$ bậc tự do và mỗi đuôi 2,5%. Với $R=5$, $t^*$ xấp xỉ $2{,}776$.

$$
\begin{aligned}
\bar{x}
  &= \frac{1}{R}\sum_{r=1}^{R}x_r,\\[3pt]
s
  &= \sqrt{\frac{\displaystyle\sum_{r=1}^{R}(x_r-\bar{x})^2}{R-1}},\\[5pt]
\mathrm{SE}
  &= \frac{s}{\sqrt R},\\
t^* &= t_{0.975,\,R-1},\\
\text{KTC}_{95\%}
  &= \left[\,\bar{x}-t^*\,\mathrm{SE},\,
              \bar{x}+t^*\,\mathrm{SE}\,\right].
\end{aligned}
$$

**Sai số và mức giảm có hai mẫu số khác nhau.** Với một chỉ tiêu của một mô hình, $\theta$ là chuẩn lý thuyết và $\bar{x}$ là trung bình ns-3. Khi so sánh hai mô hình, chọn M/M/c làm mốc và gọi $X$ là D/M/c hoặc M/D/c.

$$
\begin{aligned}
e_{\mathrm{abs}}&=\lvert\bar{x}-\theta\rvert,\\
e_{\mathrm{rel}}&=\frac{e_{\mathrm{abs}}}{\theta}\times100\%,\qquad \theta>0,\\
r_{T_q}(X)&=\frac{T_q^{M/M/c}-T_q^X}{T_q^{M/M/c}}\times100\%.
\end{aligned}
$$

Khi tính mức giảm, dùng hai giá trị lý thuyết với nhau hoặc hai trung bình ns-3 của **cùng thí nghiệm**. Chẳng hạn, nếu xác suất chờ từ 51% xuống 30%, chênh lệch là 21 điểm phần trăm, còn mức giảm tương đối khoảng 41%.

KTC dùng để mô tả độ bất định của **trung bình qua các lần chạy**. KTC của $T_q$ không cho biết 95% yêu cầu riêng lẻ phải chờ bao lâu. Khi số lần lặp ít và sự kiện chờ hiếm, KTC Student-t có thể đi xuống dưới 0 hoặc co về $[0,0]$. CSV giữ cận tính được. Trên đồ thị, các trục xác suất và thời gian chờ bắt đầu từ 0. Cần kiểm tra cả `total_waited_arrivals` trước khi kết luận từ điểm rất nhỏ.

<a id="ket-qua"></a>

## 3. Kết quả và cách đọc 12 hình

<a id="bai-33"></a>

### 3.1 Bài 3.3 và điểm kiểm tra bằng tay

Bài 3.3 cho máy chủ có bốn lõi, tốc độ đến 120 yêu cầu/phút và mỗi lõi phục vụ 40 yêu cầu/phút. Đổi về giây trước khi tính thời gian. [Bài 3.3, Chương 3, slide 93](../Lecturer/03-Queueing%20Theory.pdf#page=93)

$$
\begin{aligned}
c &= 4,\\
\lambda
 &= 120\,\mathrm{min}^{-1}
  = 2\,\mathrm{s}^{-1},\\
\mu
 &= 40\,\mathrm{min}^{-1}
  = \frac{2}{3}\,\mathrm{s}^{-1},\\
a &= \frac{\lambda}{\mu}
   = \frac{2}{2/3}
   = 3,\\
\rho &= \frac{a}{c}
      = \frac{3}{4}
      = 0{,}75 < 1.
\end{aligned}
$$

**Bước 1. Tính xác suất phải chờ cho M/M/4.** Tính phần tổng hữu hạn và phần đuôi trong mẫu số của Erlang C, sau đó thế vào $C(c,a)$. [Chương 3, slide 48, (3.79)](../Lecturer/03-Queueing%20Theory.pdf#page=48)

$$
\begin{aligned}
\sum_{i=0}^{c-1}\frac{a^i}{i!}
  &= 1+3+\frac{3^2}{2!}+\frac{3^3}{3!}\\
  &= 13,\\[3pt]
\frac{a^c}{c!(1-\rho)}
  &= \frac{3^4}{4!(1-0{,}75)}\\
  &= 13{,}5,\\[3pt]
p(t_q>0)
  &= C(4,3)\\
  &= \frac{13{,}5}{13+13{,}5}\\
  &= \frac{27}{53}
   \simeq 50{,}9434\%.
\end{aligned}
$$

**Bước 2. Tính độ dài hàng, thời gian chờ và thời gian trong hệ.** Dùng công thức (3.81), (3.85) và (3.86). [Chương 3, slide 49–50](../Lecturer/03-Queueing%20Theory.pdf#page=49)

$$
\begin{aligned}
N_q
  &= \frac{\rho}{1-\rho}\,C(c,a)\\
  &= \frac{0{,}75}{1-0{,}75}\,\frac{27}{53}\\
  &= \frac{81}{53}
   \simeq 1{,}528302\ \text{yêu cầu},\\[4pt]
T_q
  &= \frac{N_q}{\lambda}\\
  &= \frac{81}{106}\,\mathrm{s}
   \simeq 0{,}764151\,\mathrm{s},\\[4pt]
T &= T_q+\frac{1}{\mu}\\
  &= \frac{81}{106}\,\mathrm{s}+\frac{3}{2}\,\mathrm{s}\\
  &= \frac{120}{53}\,\mathrm{s}
   \simeq 2{,}264151\,\mathrm{s}.
\end{aligned}
$$

**Bước 3. Giữ nguyên tốc độ và thay từng phân phối.** Với D/M/4, khoảng đến luôn là 0,5 s. Nghiệm $\alpha\simeq0{,}545605$ và xích tại lượt đến cho $p(t_q>0)\simeq0{,}302236$. Thế vào §1.6 thu được $T_q\simeq0{,}249427$ s. Với M/D/4, $D=1{,}5$ s và $\lambda D=3$. Từ xích ở [§1.7](#ly-thuyet-mdc), $\sum_{j\ge4}\pi_j\simeq0{,}490437$ và $N_q\simeq0{,}800883$. Chia $N_q$ cho 2 yêu cầu/s cho $T_q\simeq0{,}400442$ s.

**Bước 4. Đối chiếu đủ chín chỉ tiêu.** Trong từng ô, số bên trái là **lý thuyết**, số bên phải là **trung bình ns-3**. Các dòng mô phỏng ở bảng này thuộc `server_sweep` với `servers=4`. Dấu phẩy là dấu thập phân.

| Chỉ tiêu | M/M/4 | D/M/4 | M/D/4 |
|---|---:|---:|---:|
| Phải chờ | 50,9434% / 51,1274% | 30,2236% / 30,2266% | 49,0437% / 48,9663% |
| $N_q$ (yêu cầu) | 1,528302 / 1,559077 | 0,498855 / 0,498112 | 0,800883 / 0,799571 |
| $T_q$ (s) | 0,764151 / 0,777763 | 0,249427 / 0,249055 | 0,400442 / 0,399783 |
| $T$ (s) | 2,264151 / 2,274146 | 1,749427 / 1,748570 | 1,900442 / 1,899783 |
| $N$ (yêu cầu) | 4,528302 / 4,558738 | 3,498855 / 3,497193 | 3,800883 / 3,799465 |
| $U$ | 75,000% / 74,992% | 75,000% / 74,977% | 75,000% / 74,997% |
| Yêu cầu/s | 2,000000 / 2,004586 | 2,000000 / 2,000020 | 2,000000 / 1,999924 |
| Mbps | 0,001024000 / 0,001026348 | 0,001024000 / 0,001024010 | 0,001024000 / 0,001023961 |
| $T_s$ (s) | 1,500000 / 1,496383 | 1,500000 / 1,499515 | 1,500000 / 1,500000 |

Nguồn số liệu gồm ba [bảng lý thuyết](results/analytical/) và ba [bảng mô phỏng](results/simulation/). So với M/M/4, $T_q$ của D/M/4 giảm 67,36% theo lý thuyết và 67,98% theo mô phỏng. M/D/4 giảm lần lượt 47,60% và 48,60%. Các mức giảm này tính trên **thời gian chờ**. Nếu người dùng quan tâm thời gian trong hệ, cả ba vẫn phải cộng trung bình 1,5 giây phục vụ.

### 3.2 Cách đọc sáu hình lý thuyết và mô phỏng riêng

Hình 1–9 dùng lưới `load_sweep`. Bốn ô theo thứ tự từ trái sang phải, trên xuống dưới là xác suất phải chờ, $N_q$, $T_q$ và $T$. Trục ngang là tỷ lệ tải $\rho$. Mỗi màu giữ cùng nghĩa qua chín hình.

| Dấu và màu | Tròn xanh dương | Vuông cam | Tam giác xanh lục | Hình thoi vàng | Tam giác ngược tím |
|---|---:|---:|---:|---:|---:|
| Số worker $c$ | 1 | 2 | 4 | 6 | 8 |

Muốn đối chiếu Bài 3.3, theo đường xanh lục đến $\rho=0{,}75$. Hình 1–3 đặt dấu ở các giá trị **tính được**. Hình 4–6 nối các **trung bình mô phỏng**. Ở Hình 7–9, đường là lý thuyết còn điểm là trung bình ns-3. Trục dọc thay đổi thang theo từng hình, nên cần so con số ở cùng tọa độ thay vì nhìn chiều cao bằng mắt.

#### Hình 1. M/M/c theo Erlang C

![Bốn chỉ tiêu lý thuyết M/M/c theo tải và số worker](results/figures/analytical_MMc.png)

Đường xanh dương ở ô xác suất chờ đi theo $p(t_q>0)=\rho$ vì $c=1$. Với $c=4$, khi tải tăng từ 90% lên 95%, công suất dư giảm từ 16 xuống 8 yêu cầu/phút trong khi xác suất chờ tăng từ 78,78% lên 89,14%. Trong $T_q=C(c,a)/(c\mu-\lambda)$, tử số tăng còn mẫu số giảm một nửa. Vì vậy $T_q$ tăng từ 2,954 lên 6,686 s, hơn gấp đôi. [Bảng M/M/c](results/analytical/MMc.csv)

#### Hình 2. D/M/c với khoảng đến cố định

![Bốn chỉ tiêu lý thuyết D/M/c theo tải và số worker](results/figures/analytical_DMc.png)

Với $c=4$ ở tải 60%, chỉ khoảng 9,73% yêu cầu phải chờ. Ở tải 90%, tỷ lệ tăng lên 66,52% và $T_q$ đạt 1,292 s. Dù các yêu cầu đến cách đều, một số lần phục vụ mũ có thể kéo dài qua nhiều lượt đến. Khi các worker cùng bận đủ lâu, FIFO vẫn tích tụ. Ở tải thấp, đường $T$ gần 1,5 s vì thành phần chờ nhỏ. [Bảng D/M/c](results/analytical/DMc.csv)

#### Hình 3. M/D/c với thời gian phục vụ cố định

![Bốn chỉ tiêu lý thuyết M/D/c theo tải và số worker](results/figures/analytical_MDc.png)

Ở $c=1,\rho=0{,}95$, Hình 1 và Hình 3 đều có 95% yêu cầu phải chờ. Thời gian chờ trung bình ở hai hình lần lượt là 28,50 và 14,25 s. Đây là ví dụ rõ nhất để tách **tần suất phải chờ** khỏi **độ dài mỗi lần chờ**. Với bốn worker ở tải 90%, M/D/4 vẫn có 77,54% yêu cầu phải chờ do dòng Poisson có thể đưa nhiều yêu cầu đến sát nhau. Thời gian phục vụ cố định giúp $T_q$ còn khoảng 1,500 s ở điểm này. [Bảng M/D/c](results/analytical/MDc.csv)

#### Hình 4. M/M/c mô phỏng bằng ns-3

![Trung bình mô phỏng M/M/c](results/figures/simulation_MMc.png)

Ở $c=1$, trung bình $T_q$ tăng từ 0,374 s khi tải 20% lên 28,898 s khi tải 95%. Khi tải cao, một cụm yêu cầu đến nhanh hay vài lần phục vụ lâu có thể khiến hàng mất nhiều thời gian để trở về mức thấp. Vì thế mức chờ trung bình của từng lần chạy có thể cách nhau nhiều dù số yêu cầu đo mỗi lần bằng nhau. Có thể xem hai cận KTC tại tải 95% trong CSV. [Số đo M/M/c](results/simulation/MMc.csv)

#### Hình 5. D/M/c mô phỏng bằng ns-3

![Trung bình mô phỏng D/M/c](results/figures/simulation_DMc.png)

Ở $c=4,\rho=0{,}90$, $T_q$ đo được 1,325 s. Ở tải 20%, với 6 hoặc 8 worker, không thấy lượt chờ nào trong 500.000 yêu cầu đo ở mỗi điểm. Riêng $c=6$, lý thuyết cho xác suất chờ khoảng $6{,}29\times10^{-8}$. Số lượt chờ kỳ vọng trong 500.000 yêu cầu ở trạng thái ổn định chỉ khoảng 0,031. Điểm 0 trên hình phù hợp với tình huống mẫu hiếm và chưa đủ để khẳng định xác suất thực bằng 0. [Số đo D/M/c](results/simulation/DMc.csv)

#### Hình 6. M/D/c mô phỏng bằng ns-3

![Trung bình mô phỏng M/D/c](results/figures/simulation_MDc.png)

Với bốn worker ở tải 90%, $T_q=1{,}493741$ s và $T=2{,}993741$ s. Khoảng cách 1,5 s giữa hai đại lượng đến từ thời gian phục vụ cố định của từng yêu cầu. Với M/D/c, cộng cùng một hằng số vào mỗi mẫu giữ nguyên độ lệch chuẩn, nên hai KTC cho $T$ và $T_q$ trong CSV có cùng độ rộng tính bằng giây. $T_q$ vẫn dao động giữa các lần chạy vì khoảng đến còn ngẫu nhiên. [Số đo M/D/c](results/simulation/MDc.csv)

<a id="kiem-chung"></a>

### 3.3 Ba hình kiểm chứng lý thuyết bằng ns-3

Chọn đúng $c$ và $\rho$, rồi so giá trị trên đường lý thuyết với điểm trung bình ns-3. Để kiểm tra lý thuyết có nằm trong KTC 95% hay không, lấy hai cận ở cùng cấu hình trong CSV hoặc xem bảng kiểm chứng. Mỗi hình có $5\times8\times4=160$ đối chiếu theo tải. Thí nghiệm tăng worker đóng góp thêm 20 đối chiếu mỗi mô hình. [Bảng tổng hợp kiểm chứng](#tong-hop)

#### Hình 7. Kiểm chứng M/M/c

![Đường Erlang C và các điểm trung bình ns-3 của M/M/c](results/figures/validate_MMc.png)

Ở $c=4,\rho=0{,}90$, đường Erlang C cho $T_q=2{,}954075$ s. Trung bình đo là 3,017973 s, sai số tương đối khoảng 2,16%. Giá trị lý thuyết nằm trong KTC của cấu hình này. Bảng kiểm chứng ghi **150/160** đối chiếu theo tải có KTC chứa chuẩn. Khi KTC rộng, việc chứa chuẩn vẫn có thể đi kèm sai số tuyệt đối đáng kể. [Dữ liệu M/M/c](results/simulation/MMc.csv)

#### Hình 8. Kiểm chứng D/M/c

![Đường lý thuyết xích tại lượt đến và các điểm ns-3 D/M/c](results/figures/validate_DMc.png)

Có **136/160** đối chiếu chứa chuẩn. Tại $c=4,\rho=0{,}75$, $T_q$ lý thuyết 0,249427 s cao hơn cận trên trong bảng bên dưới, dù chênh lệch so với trung bình 0,243516 s chỉ 5,91 ms. Những điểm tải thấp không quan sát được lượt chờ có thể cho KTC suy biến, làm giảm số đối chiếu chứa chuẩn. Riêng với $c=1$, chuẩn $T_q$ của D/M/1 nằm trong KTC ở cả tám mức tải. [Kiểm tra D/M/1](results/summary.md)

#### Hình 9. Kiểm chứng M/D/c

![Đường lý thuyết M/D/c theo bước phục vụ cố định và các điểm ns-3](results/figures/validate_MDc.png)

Có **153/160** đối chiếu chứa chuẩn. Với bốn worker, tại tải 90% lý thuyết cho $T_q=1{,}499949$ s và mô phỏng cho 1,493741 s. Tại tải 95%, chuẩn 3,367026 s nằm trong KTC [3,272360 – 3,521733] s của trung bình 3,397046 s. Sai số tương đối của điểm này khoảng 0,89%, còn trung bình trên 45 cấu hình là 0,533%. [Bảng M/D/c và hai cận KTC](results/simulation/MDc.csv)

**Hai lần thử cùng thông số, khác dãy ngẫu nhiên.** Bài 3.3 xuất hiện ở cả hai phép quét. Dưới đây là ba ví dụ về $T_q$ tính bằng giây. Mỗi ô mô phỏng ghi trung bình và KTC 95%.

| Mô hình | Chuẩn | `load_sweep` tại 75% | `server_sweep` tại 4 worker |
|---|---:|---|---|
| M/M/4 | 0,764151 | 0,749853 [0,726917 – 0,772789] | 0,777763 [0,757492 – 0,798034] |
| D/M/4 | 0,249427 | 0,243516 [0,238686 – 0,248345] | 0,249055 [0,235532 – 0,262577] |
| M/D/4 | 0,400442 | 0,398983 [0,395866 – 0,402100] | 0,399783 [0,395892 – 0,403675] |

Với M/D/4, cả hai KTC đều chứa chuẩn. Với D/M/4, KTC của `server_sweep` chứa chuẩn, còn KTC của `load_sweep` có cận trên thấp hơn chuẩn. Hai phép quét cấp các dãy ngẫu nhiên riêng theo mã điểm. Khi trích số đo, cần ghi tên thí nghiệm cùng với $c$ và $\rho$.

<a id="hinh-10"></a>

### 3.4 Hình 10. So sánh lý thuyết ba mô hình trên toàn lưới tải

![Bốn đồ thị đường so sánh lý thuyết ba mô hình theo tải với năm số worker](results/figures/compare_models.png)

**Đọc màu trước, kiểu nét sau.** Hình này chỉ vẽ giá trị lý thuyết. Màu chỉ $c$ như Hình 1–9. Trong cùng một màu, nét liền là M/M/c, nét đứt là D/M/c và nét gạch chấm là M/D/c. Để so sánh ba mô hình ở cùng điều kiện, giữ **cùng một màu và cùng một hoành độ**. Để nhìn rõ những đường gần nhau, dùng bảng tại $c=4,\rho=0{,}90$ bên dưới.

| Mô hình | Phải chờ | $N_q$ (yêu cầu) | $T_q$ (s) | $T$ (s) |
|---|---:|---:|---:|---:|
| M/M/4 | 78,7753% | 7,089779 | 2,954075 | 4,454075 |
| D/M/4 | 66,5175% | 3,100242 | 1,291767 | 2,791767 |
| M/D/4 | 77,5437% | 3,599877 | 1,499949 | 2,999949 |

**Ô trên trái — xác suất phải chờ.** M/M/4 và M/D/4 chênh khoảng 1,23 điểm phần trăm ở tải 90%. Cùng dùng nguồn Poisson nên cả hai đều có thể nhận một cụm yêu cầu liên tiếp lúc bốn worker đang bận. D/M/4 giữ khoảng đến cố định nên loại bỏ các cụm đến sát nhau. Xác suất phải chờ giảm xuống 66,52% ở điểm này.

**Ô trên phải — số yêu cầu đang chờ.** Ở cùng điểm, $\lambda=0{,}9\times4\times40/60=2{,}4$ yêu cầu/s. Theo Little, $N_q=2{,}4T_q$. Chẳng hạn M/D/4 có trung bình $2{,}4\times1{,}499949\approx3{,}600$ yêu cầu trong FIFO. Chênh lệch $N_q$ so với M/M/4 gần 3,49 yêu cầu, lớn dù hai xác suất chờ rất gần nhau.

**Ô dưới trái — thời gian chờ.** Một cách giải thích dễ kiểm tra là tách hai yếu tố tạo nên trung bình.

$$
T_q=\Pr(t_q>0)\,E[t_q\mid t_q>0].
$$

Tại Bài 3.3 ở tải 75%, chỉ xét nhóm thực sự phải chờ thì M/M/4 chờ trung bình $0{,}764151/0{,}509434\approx1{,}500$ s. M/D/4 chờ $0{,}400442/0{,}490437\approx0{,}816$ s. Khi chuyển sang phục vụ cố định, xác suất phải chờ giảm khoảng 1,90 điểm phần trăm, còn độ dài trung bình của mỗi lần chờ giảm rõ rệt. **Đây là lý do $T_q$ có thể giảm 47,60% dù hai đường xác suất chờ gần trùng.** Đại lượng có điều kiện này được suy ra để giải thích hình, không thêm cột đo mới.

**Ô dưới phải — thời gian trong hệ.** Cả ba cộng cùng $1/\mu=1{,}5$ s vào $T_q$. So với M/M/4 ở tải 90%, M/D/4 giảm khoảng 1,454 s ở cả $T_q$ lẫn $T$. Tỷ lệ giảm theo phần trăm nhỏ hơn khi xét $T$ vì mẫu số gồm cả phần phục vụ cố định về trung bình.

**Nếu đổi màu mà giữ $\rho$ thì sao?** Ở $\rho=0{,}90$, đường M/M/1 ứng với 36 yêu cầu/phút, còn M/M/8 ứng với 288 yêu cầu/phút. $T_q$ giảm từ 13,500 s xuống 1,315 s, trong khi $N_q$ chỉ giảm từ 8,100 xuống 6,314. Hệ thứ hai xử lý lượng yêu cầu gấp tám lần. Muốn đánh giá lợi ích khi tăng worker cho cùng khách hàng đầu vào, chuyển sang Hình 12.

Trong **45 bộ tham số đã tính**, chuẩn $T_q$ có thứ tự D/M/c < M/D/c < M/M/c. Đây là nhận xét trên lưới của đồ án. Chưa có cơ sở từ thí nghiệm này để mở rộng thứ tự đó cho mọi phân phối đến, quy tắc xếp hàng hoặc hệ có giới hạn bộ đệm.

<a id="hinh-11"></a>

### 3.5 Hình 11. Tăng tải khi giữ bốn worker

![Chín chỉ tiêu của ba mô hình khi tải tăng từ 20% đến 95% với bốn worker](results/figures/traffic_intensity.png)

**Chú giải đổi từ Hình 11.** Xanh dương, tròn, nét liền là M/M/c. Cam, vuông, nét đứt là D/M/c. Xanh lục, tam giác, nét gạch chấm là M/D/c. Các đường thể hiện lý thuyết. Các điểm thể hiện trung bình ns-3. Đường xám ghi `Shared theory` là một giá trị lý thuyết chung cho ba mô hình. Trên các ô đó, ba dấu được dịch ngang một chút để dễ nhìn. Các dấu cạnh nhau vẫn ứng với **cùng một cấu hình**.

Ở đây trục ngang ghi **phần trăm** tải. $c=4$ và $\mu=40$ yêu cầu/phút/worker nên $\lambda=160\rho$ yêu cầu/phút. Tải 20%, 75%, 90% và 95% lần lượt ứng với 32, 120, 144 và 152 yêu cầu/phút. Bảng sau ghi **lý thuyết / trung bình ns-3** của $T_q$, tính bằng giây.

| Tải | $\lambda$ (yêu cầu/phút) | M/M/4 | D/M/4 | M/D/4 |
|---:|---:|---:|---:|---:|
| 20% | 32 | 0,004491 / 0,004552 | 0,000002 / 0,000002 | 0,003086 / 0,003050 |
| 40% | 64 | 0,056687 / 0,057006 | 0,002889 / 0,003128 | 0,034048 / 0,033891 |
| 50% | 80 | 0,130435 / 0,133814 | 0,015435 / 0,016214 | 0,074478 / 0,073863 |
| 60% | 96 | 0,269103 / 0,274160 | 0,053991 / 0,054725 | 0,147564 / 0,147610 |
| 75% | 120 | 0,764151 / 0,749853 | 0,249427 / 0,243516 | 0,400442 / 0,398983 |
| 80% | 128 | 1,118311 / 1,070702 | 0,408756 / 0,402405 | 0,579142 / 0,574989 |
| 90% | 144 | 2,954075 / 3,017973 | 1,291767 / 1,325044 | 1,499949 / 1,493741 |
| 95% | 152 | 6,685642 / 6,501407 | 3,140685 / 3,124319 | 3,367026 / 3,397046 |

#### Hàng trên. Xác suất chờ, số đang chờ và thời gian chờ

- **Trái, `Requests that must wait`.** Ở 75% tải, xác suất chờ lý thuyết là 50,94% cho M/M/4, 30,22% cho D/M/4 và 49,04% cho M/D/4. Ở 95% tải, cả ba đều vượt 82%. Khi công suất dư còn ít, việc làm đều một thành phần vẫn không loại bỏ chờ.
- **Giữa, `Average queue length`.** $N_q$ lý thuyết của M/M/4 tăng từ 7,090 ở 90% lên 16,937 ở 95%. M/D/4 tăng từ 3,600 lên 8,530, còn D/M/4 từ 3,100 lên 7,956. Ô này tăng nhanh do cả $\lambda$ lẫn $T_q$ đều tăng.
- **Phải, `Average waiting time`.** Chỉ thêm 8 yêu cầu/phút từ 144 lên 152, $T_q$ lý thuyết đã tăng khoảng 2,26 lần với M/M/4, 2,43 lần với D/M/4 và 2,24 lần với M/D/4. Khi tải tiến gần 1, lượng công việc tích tụ sau một đợt đông cần nhiều thời gian để giải phóng.

#### Hàng giữa. Thời gian trong hệ, số trong hệ và mức sử dụng

- **Trái, `Waiting + service time`.** Ở tải thấp, cả ba đường gần 1,5 s. Ở tải 95%, lý thuyết cho 8,186 s với M/M/4, 4,641 s với D/M/4 và 4,867 s với M/D/4. Độ chênh ở tải cao chủ yếu do chờ.
- **Giữa, `Total occupancy`.** $N=N_q+c\rho$. Ở 90% tải, trung bình có 3,6 worker bận. Cộng 3,6 vào từng $N_q$ ở Hình 10 cho 10,690, 6,700 và 7,200 yêu cầu trong hệ. Giá trị $N>4$ hoàn toàn hợp lý, vì chỉ số đang phục vụ bị giới hạn bởi bốn worker.
- **Phải, `Worker utilization`.** Đường xám tăng từ 20% tới 95% theo $U=\rho$. Một hệ có thể bận cùng tỷ lệ thời gian nhưng để người dùng chờ lâu hơn nếu công việc tới dồn hoặc thời gian phục vụ biến động mạnh.

#### Hàng dưới. Hai đơn vị thông lượng và thời gian phục vụ

- **Trái, `Completion throughput`.** Tốc độ hoàn tất dài hạn tăng cùng tốc độ đến, từ $32/60\approx0{,}5333$ đến $152/60\approx2{,}5333$ yêu cầu/s. Mọi điểm vẫn dưới công suất $160/60$ yêu cầu/s.
- **Giữa, `Payload throughput`.** Nhân trục đứng của ô trước với 0,000512. Thông lượng lý thuyết tăng từ khoảng 0,0002731 lên 0,0012971 Mbps. Ở tải 90% có $2{,}4\times512=1\,228{,}8$ bit/s. Hai ô có cùng hình dạng vì kích thước yêu cầu giữ nguyên.
- **Phải, `Average service time`.** Dấu tam giác M/D/4 nằm ở 1,5 s ở mọi mức tải. Các dấu M/M/4 và D/M/4 dao động quanh 1,5 s do lấy mẫu phân phối mũ. Trục tung phóng sát giá trị này nên các chênh lệch vài mili giây nhìn khá lớn.

#### Điểm cần giải thích khi giảng viên hỏi về tải 95%

Ở tải 95% với bốn worker, chuẩn D/M/4 là 3,140685 s và chuẩn M/D/4 là 3,367026 s. Trung bình ns-3 lần lượt là 3,124319 s và 3,397046 s. KTC 95% là [2,692543 – 3,556094] s cho D/M/4 (5 lượt) và [3,272360 – 3,521733] s cho M/D/4 (32 lượt).

**So sánh trực tiếp hai trung bình.** Đặt $\Delta=\bar T_q^{D/M/4}-\bar T_q^{M/D/4}$. Hai nhóm độc lập có độ lệch chuẩn mẫu lần lượt là 0,34774 s và 0,34583 s. Dùng [KTC Welch cho hiệu hai trung bình](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffmean.htm) để tính đến phương sai và số lượt khác nhau.

$$
\begin{aligned}
\Delta &= 3{,}124319-3{,}397046=-0{,}272727\ \mathrm{s},\\
\mathrm{SE}_{\Delta} &\simeq \sqrt{0{,}34774^2/5+0{,}34583^2/32}
                       =0{,}16710\ \mathrm{s},\\
\mathrm{KTC}_{95\%} &\simeq [-0{,}695;\ 0{,}149]\ \mathrm{s}.
\end{aligned}
$$

Khoảng tin cậy dùng khoảng 5,32 bậc tự do theo Welch–Satterthwaite. Khoảng chứa 0 và hiệu lý thuyết khoảng −0,226 s. Trung bình mẫu nghiêng về D/M/4, nhưng ở riêng điểm này dữ liệu chưa phân biệt rõ hai trung bình ở mức 95%. Nếu cần thu hẹp khoảng cho hiệu, năm lượt D/M/4 hiện đóng góp phần lớn vào sai số chuẩn.

<a id="hinh-12"></a>

### 3.6 Hình 12. Tăng số worker tại cùng 120 yêu cầu/phút

![Chín chỉ tiêu theo số worker từ bốn đến tám với đường mục tiêu xác suất chờ 10%](results/figures/number_of_servers.png)

Giữ nguyên chú giải màu và ký hiệu của Hình 11. Bây giờ trục ngang là số worker $c$. Đầu vào cố định ở 2 yêu cầu/s, mỗi worker vẫn phục vụ trung bình một yêu cầu trong 1,5 s. Tải dâng $a=3$ nên $\rho=3/c$. Dòng đầu tiên dưới đây tương ứng đúng ví dụ ở [§3.1](#bai-33). Các giá trị $T_q$ ghi **lý thuyết / trung bình ns-3** theo giây.

| $c$ | Tải mỗi worker | $T_q$ M/M/c | $T_q$ D/M/c | $T_q$ M/D/c |
|---:|---:|---:|---:|---:|
| 4 | 75,00% | 0,764151 / 0,777763 | 0,249427 / 0,249055 | 0,400442 / 0,399783 |
| 5 | 60,00% | 0,177114 / 0,174512 | 0,030915 / 0,030283 | 0,099102 / 0,099927 |
| 6 | 50,00% | 0,049572 / 0,050073 | 0,003641 / 0,003698 | 0,029907 / 0,029814 |
| 7 | 42,86% | 0,014117 / 0,014785 | 0,000335 / 0,000340 | 0,009190 / 0,009269 |
| 8 | 37,50% | 0,003885 / 0,003770 | 0,000023 / 0,000026 | 0,002711 / 0,002718 |

#### Cần ít nhất bao nhiêu worker để dưới 10% yêu cầu phải chờ?

Đường chấm ngang nằm ở ô **xác suất chờ**, do `WAIT_PROB_TARGET = 0.10` trong [cấu hình](config.py). Đây là mục tiêu thiết kế của đồ án. Xét từng số worker nguyên từ 4 đến 8 và chọn mức đầu tiên có $p(t_q>0)<10\%$. Với $c\le3$, hệ không thỏa điều kiện ổn định ở đầu vào này.

| Mô hình | $c$ đầu tiên đạt theo chuẩn và trung bình mẫu | Chuẩn tại $c$ này | ns-3 tại $c$ này | KTC 95% của xác suất chờ | $c$ đầu tiên có cả cận trên dưới 10% |
|---|---:|---:|---:|---:|---:|
| M/M/c | 6 | 9,914% | 9,887% | [9,535% – 10,238%] | 7 |
| D/M/c | 5 | 6,964% | 6,897% | [6,633% – 7,162%] | 5 |
| M/D/c | 6 | 9,173% | 9,144% | [9,074% – 9,214%] | 6 |

- **M/M/c.** Sáu worker cho chuẩn 9,91% và trung bình đo 9,89%. Cận trên khoảng 10,24% nên số đo còn sát ngưỡng. Ở bảy worker, cận trên còn khoảng 3,88%.
- **D/M/c.** Bốn worker cho chuẩn 30,22%. Sang năm worker, chuẩn còn 6,96% và cận trên khoảng 7,16%. Đây là mô hình cần ít worker nhất cho mục tiêu này trong lưới đã thử.
- **M/D/c.** Năm worker vẫn có xác suất chờ lý thuyết khoảng 22,12%. Sáu worker cho 9,17% và cận trên khoảng 9,21%. Cùng sáu worker, M/D/c có khoảng tin cậy nằm dưới ngưỡng, còn M/M/c có khoảng cắt ngưỡng.

**Cách trả lời khi bảo vệ.** Nếu đề bài hỏi số worker theo lý thuyết, trả lời lần lượt **6, 5, 6** cho M/M/c, D/M/c, M/D/c. Nếu nhóm chọn quy tắc thận trọng hơn là yêu cầu cả cận trên KTC mẫu cũng dưới 10%, bộ số tương ứng là **7, 5, 6**. Quy tắc thứ hai là cách đọc dữ liệu hữu hạn, không bảo đảm mọi lần vận hành tương lai đều dưới 10%.

#### Tám ô còn lại nói gì về lợi ích của việc thêm worker?

| Vị trí và chỉ tiêu | Cách đọc kết quả |
|---|---|
| Trên giữa, $N_q$ | Giữ $\lambda=2$ nên $N_q=2T_q$ theo lý thuyết khi $T_q$ tính bằng giây. M/D/c giảm từ 0,801 yêu cầu chờ ở bốn worker xuống 0,060 ở sáu worker. |
| Trên phải, $T_q$ | Với M/D/c, thêm worker thứ năm giảm thời gian chờ lý thuyết khoảng 301 ms. Thêm worker thứ tám chỉ giảm khoảng 6,48 ms so với bảy worker. Lợi ích biên giảm rõ rệt. |
| Giữa trái, $T$ | $T=T_q+1{,}5$. Ở tám worker, cả ba chuẩn đều trong khoảng 1,500–1,504 s. Muốn giảm sâu hơn cần giảm thời gian xử lý mỗi yêu cầu. |
| Chính giữa, $N$ | $N=3+N_q$. Khi hàng gần trống, vẫn có trung bình ba yêu cầu đang xử lý. Đây là lý do đường tiến về 3. |
| Giữa phải, $U$ | Số worker bận trung bình vẫn bằng 3. Năng lực được sử dụng giảm từ $3/4=75\%$ xuống $3/8=37{,}5\%$. Đổi lại hệ có nhiều vị trí rảnh hơn khi yêu cầu đến. |
| Dưới trái, yêu cầu/s | Đường xám ngang ở 2 yêu cầu/s. Nguồn D/M/c đều nên thời lượng nhận 100.000 yêu cầu gần cố định. Với nguồn Poisson, thời lượng đo ngẫu nhiên làm các trung bình dao động nhiều hơn. |
| Dưới giữa, Mbps | Đường xám ở 0,001024 Mbps. Ở bốn worker, trung bình ns-3 là 0,001026348, 0,001024010 và 0,001023961 Mbps theo thứ tự ba mô hình. Cả ba KTC tại điểm này chứa giá trị chung. Trục đứng được phóng to để thấy mức dao động nhỏ. |
| Dưới phải, $T_s$ | Thêm worker tăng khả năng xử lý đồng thời. Thời gian phục vụ trung bình của một worker vẫn là 1,5 s. Chỉ M/D/c có thời gian phục vụ bằng đúng 1,5 s cho mọi yêu cầu. |

Điều kiện thực tế cần cân nhắc là **có kiểm soát được nhịp đến hay không**. D/M/c giả định các lượt đã đến server cách đều. Nếu phải đặt thêm một bộ điều tiết trước server để tạo nhịp đều thì thời gian giữ ở bộ điều tiết chưa được tính vào $T_q$ của đồ án. Tương tự, M/D/c mô tả công việc có thời lượng cố định. Kích thước gói UDP bằng nhau chưa đủ để kết luận CPU xử lý các yêu cầu trong cùng một thời gian.

<a id="tong-hop"></a>

### 3.7 Tổng hợp độ tin cậy và phạm vi kết luận

Tổng số gói UDP gửi và nhận đều bằng 198.450.000, gồm 9.450.000 yêu cầu khởi động và 189.000.000 lượt đo. Trễ mạng lớn nhất là 2,496 µs. Mọi dòng thô đều có `flow_residual = 0`. Kết quả này kiểm tra cách đếm trong cấu hình đang chạy. Hàng vô hạn nằm ở ứng dụng, còn UDP tự nó không bảo đảm giao gói.

**Độ bao phủ trong mẫu.** Mỗi mô hình có 45 cấu hình và bốn chỉ tiêu chính. Tổng $45\times4=180$ đối chiếu gồm $p(t_q>0)$, $N_q$, $T_q$ và $T$. Năm chỉ tiêu còn lại cũng có KTC trong CSV, nhưng không được cộng vào mẫu số 180.

| Mô hình | Theo tải, 160 đối chiếu | Theo worker, 20 đối chiếu | Tổng có chuẩn trong KTC 95% |
|---|---:|---:|---:|
| M/M/c | 150 | 17 | 167/180 |
| D/M/c | 136 | 20 | 156/180 |
| M/D/c | 153 | 20 | 173/180 |

Mỗi KTC dùng số lượt của mô hình tương ứng. M/D/c dùng 32 lượt, còn M/M/c và D/M/c dùng 5 lượt. Các chỉ tiêu lấy từ cùng lượt chạy và có quan hệ với nhau. Chẳng hạn ở M/D/c, $T$ bằng $T_q$ cộng đúng 1,5 s. Một điểm $T_q$ lệch chuẩn cũng kéo theo $T$ lệch tương ứng. Do đó số đếm trên mô tả kết quả đối chiếu, không thể coi là 180 phép thử độc lập hoặc điểm phần trăm “độ chính xác của mô hình”.

**Sai số tương đối trung bình.** Từng cấu hình có cùng trọng số khi lấy trung bình theo một chỉ tiêu.

| Mô hình và các điểm đưa vào tính | $p(t_q>0)$ | $N_q$ | $T_q$ | $T$ |
|---|---:|---:|---:|---:|
| M/M/c, 45 điểm | 0,846% | 2,527% | 2,499% | 0,683% |
| D/M/c, 45 điểm | 7,404% | 7,503% | 7,502% | 0,510% |
| D/M/c, 41 điểm có ít nhất 100 lượt chờ | 1,336% | 2,328% | 2,328% | 0,539% |
| M/D/c, 45 điểm | 0,233% | 0,554% | 0,533% | 0,151% |

Bốn cấu hình D/M/c có ít hơn 100 lượt chờ trong 500.000 yêu cầu đo. Ba điểm tải 20% với $c=4,6,8$ có lần lượt 1, 0 và 0 lượt chờ. Điểm $c=8$ của `server_sweep` có 62 lượt chờ. Khi mẫu số lý thuyết rất gần 0, chênh lệch tuyệt đối nhỏ cũng đủ tạo sai số tương đối lớn. Vì vậy báo cáo giữ cả hàng đủ 45 điểm và hàng 41 điểm theo ngưỡng mô tả `MIN_WAITS_FOR_RELATIVE_ERROR`. M/M/c và M/D/c đều đạt ngưỡng ở cả 45 điểm. [Kết quả tự động](results/summary.md) · [Thông tin lần chạy](results/raw/run_info.json)

### 3.8 Demo NetAnim và giới hạn thí nghiệm

Ba tệp minh họa cùng dùng $c=4,\rho=0{,}90$, 200 yêu cầu và 0 warmup. Mở XML trong NetAnim rồi bấm Play hoặc Step. Nhãn FIFO đếm số đang chờ, Busy đếm số đang phục vụ. Trong **Stats → Counter Tables**, đối chiếu ba bộ đếm ở node server.

| Tệp demo | FIFO lớn nhất | Số worker bận lớn nhất | Cuối lượt chạy, FIFO / Busy / Completed |
|---|---:|---:|---|
| [M/M/c](results/animation/poisson.xml) | 12 | 4 | 0 / 0 / 200 |
| [D/M/c](results/animation/constant.xml) | 6 | 4 | 0 / 0 / 200 |
| [M/D/c](results/animation/mdc.xml) | 6 | 4 | 0 / 0 / 200 |

Hai trace có cùng giá trị FIFO cực đại 6 vẫn có thể có số yêu cầu chờ trung bình và thời gian chờ khác nhau. Cực đại chỉ cho biết đỉnh trong một lượt ngắn. Các bảng thống kê dùng 1.890 lượt thí nghiệm riêng. Kết luận định lượng giới hạn ở nguồn tổng hợp, FIFO chung, worker đồng nhất, tải dưới 1, gói 64 byte và liên kết nhanh của dự án.

<a id="thu-muc"></a>

## 4. Cấu trúc thư mục và vai trò từng tệp

Tại thư mục gốc, `main.py` là điểm chạy thí nghiệm, `mmc-queue.cc` là mô hình ns-3, `lab/` hỗ trợ các bước tính và kiểm chứng, còn `results/` lưu toàn bộ dữ liệu và hình đọc trong báo cáo.

```text
CSKTM-mmc-queue-2026.1/
├── config.py
├── main.py
├── mmc-queue.cc
├── visualize.py
├── lab/
│   ├── build.py
│   ├── experiment.py
│   ├── report.py
│   └── theory.py
├── tests/
│   └── test_queue.py
├── results/
│   ├── analytical/      MMc.csv, DMc.csv, MDc.csv
│   ├── simulation/      MMc.csv, DMc.csv, MDc.csv
│   ├── figures/         12 PNG ở mục 3
│   ├── animation/       poisson.xml, constant.xml, mdc.xml
│   ├── raw/             replications.csv, run_info.json
│   └── summary.md
├── README.md
├── Queueing Systems.pptx
├── Report.md
├── Network Fuldamental.docx
├── Network Fuldamental - Tiếng Việt.docx
├── requirements.txt
├── .gitignore
├── .deps/
├── .venv/
└── __pycache__/         có thể xuất hiện cả trong lab/ và tests/
```

### 4.1 Tệp đầu vào, mã và tài liệu

| Tệp hoặc thư mục | Vai trò |
|---|---|
| [`config.py`](config.py) | Định nghĩa tốc độ, lưới, số mẫu, seed, tên chỉ tiêu và thư mục đầu ra. |
| [`main.py`](main.py) | CLI chính. Tính chuẩn lý thuyết, tạo các lần lặp ns-3, ghi kết quả và điều phối kiểm chứng, vẽ, xuất demo. |
| [`mmc-queue.cc`](mmc-queue.cc) | Hai node IPv4/UDP point-to-point, ứng dụng phát, ứng dụng FIFO với $c$ worker, bộ đo, trace CSV và NetAnim. |
| [`visualize.py`](visualize.py) | Vẽ 12 đồ thị từ dữ liệu đã lưu. Khi chạy trực tiếp, tạo một demo XML và có thể mở viewer. |
| [`lab/build.py`](lab/build.py) | Chuẩn bị và biên dịch ns-3.41, tìm executable, có luồng cài/build NetAnim tùy chọn. |
| [`lab/experiment.py`](lab/experiment.py) | Kiểu cấu hình, đổi đơn vị, I/O CSV, gọi executable, sinh run number và tính KTC. |
| [`lab/theory.py`](lab/theory.py) | Các bộ giải lý thuyết M/M/c, D/M/c và M/D/c dùng chung cho bước sinh bảng và kiểm chứng. |
| [`lab/report.py`](lab/report.py) | Tính lại lý thuyết và thống kê, so với các bảng đã lưu, rồi xuất báo cáo tự động. |
| [`tests/test_queue.py`](tests/test_queue.py) | 21 phép kiểm thử bằng `unittest`, gồm kiểm thử công thức, trace và pipeline đầy đủ với mẫu rút gọn. |
| [`README.md`](README.md) | Hướng dẫn chạy, đổi tham số, mở demo và tóm tắt công thức/kết quả. |
| [`Queueing Systems.pptx`](Queueing%20Systems.pptx) | Tệp trình chiếu có sẵn trong thư mục. Các bảng và hình dùng trong báo cáo Markdown này lấy từ `results/`. |
| `Report.md` | Báo cáo Markdown này, có thể học theo mục lý thuyết, hình và tra cứu hàm. |
| [`Network Fuldamental.docx`](Network%20Fuldamental.docx), [`Network Fuldamental - Tiếng Việt.docx`](Network%20Fuldamental%20-%20Ti%E1%BA%BFng%20Vi%E1%BB%87t.docx) | Hai bản báo cáo môn học dạng Word. Bản đầu mở đầu bằng tiếng Anh, bản có hậu tố Tiếng Việt mở đầu bằng tiếng Việt. Pipeline lấy tham số từ mã Python. |
| [`requirements.txt`](requirements.txt) | Ràng buộc phiên bản NumPy, SciPy và Matplotlib. Phiên bản dùng ở lần chạy đã lưu nằm trong manifest. |
| [`.gitignore`](.gitignore) | Mẫu bỏ qua môi trường ảo, dependency cục bộ, cache Python và cache pytest. |
| `.deps/ns-3.41/`, `.deps/ns-3.41.tar.gz` | Thư viện/mã nguồn ns-3 cục bộ và gói nguồn. `scratch/mmc-queue.cc` liên kết tới mã C++ gốc. Executable nằm tại `build/scratch/ns3.41-mmc-queue` bên trong cây ns-3. |
| `.deps/netanim-3.109/`, `.deps/qt5/`, `.deps/qt5-packages/` | Mã/build chương trình phát NetAnim và các tệp Qt lấy về để build cục bộ. |
| `.venv/` | Môi trường Python của project. `.venv/bin/python` chạy các lệnh trong báo cáo. |
| `__pycache__/` | Bytecode do Python sinh cho các module để tăng tốc tải. |

`Lecturer/` nằm cạnh thư mục dự án. [`lab_materials/`](../lab_materials/) cũng nằm bên ngoài. README ghi nhận đã vận dụng mẫu warmup và đối chiếu trong `mm1.py`, cách ghi trace trong `network_lab.cc` và cách lập lịch từ `window_lab.cc`. Pipeline chạy bằng các tệp trong cây ở trên.

### 4.2 Toàn bộ 24 tệp kết quả

Mỗi bảng lý thuyết hoặc mô phỏng có 45 dòng dữ liệu. Lọc theo `point_id` để tra một điểm. Dùng `experiment`, `servers`, `lambda_per_minute` và `mu_per_minute` để tìm ba dòng tương ứng giữa các mô hình. Hai bảng dưới đây liên kết tới đủ $6+12+3+3=24$ tệp.

| Mô hình | Lý thuyết | Trung bình và KTC | Lý thuyết theo tải | Mô phỏng theo tải | Kiểm chứng | NetAnim |
|---|---|---|---|---|---|---|
| M/M/c | [MMc.csv](results/analytical/MMc.csv) | [MMc.csv](results/simulation/MMc.csv) | [Hình 1](results/figures/analytical_MMc.png) | [Hình 4](results/figures/simulation_MMc.png) | [Hình 7](results/figures/validate_MMc.png) | [poisson.xml](results/animation/poisson.xml) |
| D/M/c | [DMc.csv](results/analytical/DMc.csv) | [DMc.csv](results/simulation/DMc.csv) | [Hình 2](results/figures/analytical_DMc.png) | [Hình 5](results/figures/simulation_DMc.png) | [Hình 8](results/figures/validate_DMc.png) | [constant.xml](results/animation/constant.xml) |
| M/D/c | [MDc.csv](results/analytical/MDc.csv) | [MDc.csv](results/simulation/MDc.csv) | [Hình 3](results/figures/analytical_MDc.png) | [Hình 6](results/figures/simulation_MDc.png) | [Hình 9](results/figures/validate_MDc.png) | [mdc.xml](results/animation/mdc.xml) |

| Tệp dùng chung | Cách sử dụng |
|---|---|
| [`figures/compare_models.png`](results/figures/compare_models.png) | Hình 10, so sánh lý thuyết ba hàng đợi tại năm số worker theo tải. |
| [`figures/traffic_intensity.png`](results/figures/traffic_intensity.png) | Hình 11, chín chỉ tiêu khi cố định bốn worker và tăng $\lambda$. |
| [`figures/number_of_servers.png`](results/figures/number_of_servers.png) | Hình 12, chín chỉ tiêu khi giữ nhu cầu và tăng $c$. |
| [`raw/replications.csv`](results/raw/replications.csv) | 1.890 dòng số liệu, mỗi dòng ứng với một cấu hình và một lần lặp. Dùng để kiểm chứng thông lượng, bảo toàn và KTC. |
| [`raw/run_info.json`](results/raw/run_info.json) | Phiên bản ns-3, hash mã C++, kích thước gói, lưới, thiết lập, số đếm và kết quả kiểm chứng. |
| [`summary.md`](results/summary.md) | Tự sinh sau bước kiểm chứng. Có đối chiếu D/M/1 và M/D/1, sai số, $T_q$ và thông lượng ba mô hình. |

Trong `simulation/`, cột không có hậu tố như `avg_wait_s` là trung bình qua các lần lặp. Các hậu tố `_std`, `_se`, `_ci95_low`, `_ci95_high` lần lượt chỉ độ lệch chuẩn mẫu, sai số chuẩn và hai cận KTC. Trong `raw/replications.csv`, cùng tên `avg_wait_s` lại là số đo của **một** lần chạy.

<a id="ma-nguon"></a>

## 5. Giải thích mã nguồn theo từng hàm

Trong các bảng, **đầu ra** bao gồm giá trị trả về và tác dụng như cập nhật trạng thái, tạo file hoặc ghi stdout. Hàm C++ kiểu `void` và hàm Python kết thúc tự nhiên không trả về số đo trực tiếp. Các vị trí dòng là điểm bắt đầu trong mã nguồn tại thời điểm lập báo cáo.

### 5.1 `config.py` — bộ tham số dùng chung

[`config.py`](config.py) chỉ khai báo hằng và đường dẫn. Module không có hàm tự định nghĩa.

| Nhóm | Tên và tác dụng |
|---|---|
| Lưới tải | `SERVICE_RATE_PER_MINUTE = 40.0` là $\mu$ của một worker. `LOAD_SERVER_VALUES` và `RHO_VALUES` xác định $c$ và $\rho$. `scenarios()` suy ra $\lambda$. |
| Tăng worker | `FIXED_ARRIVAL_RATE_PER_MINUTE = 120.0` và `SERVER_VALUES = (4,5,6,7,8)`. Số worker phải lớn hơn tải dâng, tức lớn hơn 3 với cấu hình mặc định. `WAIT_PROB_TARGET = 0.10` vẽ đường mục tiêu. |
| Liên kết | `LINK_DATA_RATE = "1Gbps"`, `LINK_DELAY = "1us"` và `REQUEST_BYTES = 64` được truyền xuống C++. Kích thước payload dùng chung cho cả ba mô hình. |
| Kích thước thí nghiệm | `DEFAULT_WARMUP`, `DEFAULT_ARRIVALS`, `DEFAULT_REPLICATIONS`, `DEFAULT_SEED` lần lượt là 5.000, 100.000, 5/5/32 theo mô hình, 2026. `MIN_WAITS_FOR_RELATIVE_ERROR = 100` đặt ngưỡng cho hàng sai số mô tả bổ sung. |
| Chạy nhanh | `QUICK_RUN` mặc định `False`. Khi bật, warmup 100, đo 1.000, lặp 3, ghi tại `QUICK_OUTPUT_DIR` (thư mục tạm hệ thống). `OUTPUT_DIR` chọn thư mục mặc định theo cờ này. |
| Demo | `DEMO_SERVERS`, `DEMO_RHO`, `DEMO_ARRIVALS`, `DEMO_RUN` là 4, 0,90, 200 và 1. |
| Quy ước tên | `ARRIVAL_MODELS` liệt kê hai kiểu nguồn. `QUEUE_MODELS` ghép khoảng đến và thời gian phục vụ thành ba mô hình như §2.1. `MODEL_LABELS`, `MODEL_FILES`, `ANALYTICAL_TABLES`, `THEORY_LABELS` thống nhất nhãn và tên file. `EXPERIMENTS` đặt tên hai phép quét. `PRIMARY_METRICS` là 4 chỉ tiêu chính, `METRICS` gồm đủ 9 chỉ tiêu. |

### 5.2 Lý thuyết trong `lab/theory.py` và điều phối trong `main.py`

[`main.py`](main.py) điều phối chạy ns-3. [`lab/theory.py`](lab/theory.py) cung cấp cùng bộ giải cho bước sinh bảng và bước kiểm chứng. Quy ước tham số trong các hàm tính lý thuyết là $\lambda$ và $\mu$ theo **giây**, $c$ là số worker. `point` là một đối tượng `Scenario`.

| Hàm và dòng | Đầu vào | Xử lý và cơ sở | Đầu ra |
|---|---|---|---|
| [`erlang_c`, 13](lab/theory.py#L13) | `arrival_rate, service_rate, servers` | Kiểm tra điều kiện §1.3, cho phép $\lambda=0$ trong công thức. Tính tải dâng, tải trên mỗi worker, tổng hữu hạn và tổng đuôi như §1.5. | $C(c,a)$, xác suất phải chờ. |
| [`metrics_from_wait`, 34](lab/theory.py#L34) | $\lambda$, $\mu$, $c$, `wait_prob, wait` | Tính thời gian phục vụ, thời gian trong hệ, số yêu cầu, tỷ lệ bận và thông lượng theo §1.4 và §2.5–2.6. | Dict chín chỉ tiêu cùng tên cột kết quả. |
| [`mmc_metrics`, 63](lab/theory.py#L63) | $\lambda$, $\mu$, $c$ | Gọi `erlang_c`, tính thời gian chờ theo (3.85) ở §1.5 rồi gọi `metrics_from_wait`. | Dict chuẩn M/M/c. |
| [`decay_rate`, 73](lab/theory.py#L73) | $\lambda$, $\mu$, $c$, `arrival_model` mặc định `constant` | Với Poisson trả tải $\rho$. Với nguồn đều, giải phương trình đổi biến bên dưới bằng `brentq` trên đoạn từ $10^{-12}$ tới 1. `expm1(x)` tính hàm mũ trừ một chính xác hơn gần 0. | Tỷ số đuôi $\alpha$ của §1.6, đặt tên `sigma` trong mã. |
| [`stationary_distribution`, 92](lab/theory.py#L92) | Ma trận chuyển `transition` | Lập $(P-I)^\mathsf{T}$, thay hàng đầu bằng điều kiện chuẩn hóa, giải hệ tuyến tính và kiểm tra khối lượng cuối. Dùng chung cho D/M/c và M/D/c. | Vector xác suất dừng `pi`. |
| [`arrival_epoch_metrics`, 105](lab/theory.py#L105) | $\lambda$, $\mu$, $c$, `arrival_model` | Chọn mức cắt $K$ từ $\alpha$ và ngưỡng đuôi. Lập ma trận $Q_{\mathrm d}$ với `np.minimum(states, servers) * service_rate`. Tính ma trận chuyển theo từng nguồn ở §1.6, dời chỉ số lên một khi yêu cầu gia nhập và giải hệ cân bằng ở dưới. Kiểm tra xác suất ở trạng thái cắt rồi tính xác suất chờ và thời gian chờ trung bình. | Dict chín chỉ tiêu và `sigma`. Báo lỗi nếu cắt quá sớm hoặc K quá lớn. |
| [`dmc_metrics`, 150](lab/theory.py#L150) | $\lambda$, $\mu$, $c$ | Gọi bộ giải xích với `arrival_model="constant"`. | Dict chuẩn D/M/c có $\alpha$ ở cột `sigma`. |
| [`mdc_metrics`, 158](lab/theory.py#L158) | $\lambda$, $\mu$, $c$ | Áp dụng §1.7. `mean_arrivals` là $\lambda/\mu$, `queued` là số còn lại sau khi bỏ phần đang phục vụ. Dịch phân phối Poisson theo số còn lại, gộp đuôi ở cột cuối rồi gọi `stationary_distribution`. Dùng PASTA và Little. | Chín chỉ tiêu lý thuyết M/D/c. |
| [`analytical_point`, 195](lab/theory.py#L195) | `point` | Tra bộ giải theo `point.model` rồi ghép metadata với kết quả lý thuyết. | Một dict chứa ID, tham số và chỉ tiêu. |
| [`run_analytical_experiments`, 29](main.py#L29) | `output_dir`, cờ `save` | Tạo lưới, tính mọi điểm. Khi ghi và đã có manifest thì kiểm tra lưới mô phỏng cũ khớp lưới mới. | Danh sách dòng chuẩn. Ghi ba CSV lý thuyết nếu `save=True`. |
| [`run_simulation_experiments`, 50](main.py#L50) | `output_dir, settings, theory` tùy chọn | Tìm binary một lần. Lặp từng điểm theo số lượt của mô hình, lấy run number, chạy `simulate_once`, tính thống kê từng nhóm. Tính lý thuyết nếu chưa được truyền vào. | Danh sách dòng tổng hợp. Ghi CSV thô, bảng hai phương pháp và manifest. |
| [`write_run_info`, 92](main.py#L92) | `output, settings, points, summaries` | Lấy seed, kích thước mẫu, thiết lập, Python/thư viện, dấu thời gian UTC, SHA-256 của mã C++, số byte payload, định nghĩa Mbps, thông tin ns-3 và tổng từng điểm. | Ghi `raw/run_info.json`. |
| [`run_stages`, 129](main.py#L129) | Danh sách `stages`, `output, settings` | Điều phối `analytical` → `sim` → `validate` → `plot` → `animation` khi đủ bước. Tái dùng lý thuyết tính sẵn và in thời gian thực thi từng bước. | Tạo các file theo bước được chọn. |
| [`main`, 159](main.py#L159) | Tham số CLI với mặc định từ `config.py` | Đọc các tùy chọn chạy. `--reps N` ghi đè số lượt cho cả ba mô hình. Khi bỏ qua tùy chọn này, chế độ đầy đủ dùng cấu hình 5/5/32. | Gọi build hoặc chạy các bước và in vị trí kết quả. Lỗi dự kiến cho thông báo CLI và mã thoát 1. |

Để tìm $\alpha$ trong `decay_rate()`, chương trình đổi biến sang $t$, dùng vế trái trừ vế phải và tìm nghiệm dương. Nó thực hiện phần hàm mũ trừ một bằng `expm1`.

$$
\begin{aligned}
t &= 1-\alpha,\\
1-t &= \exp\!\left(-\frac{t}{\rho}\right),\\
0 &= -t-\operatorname{expm1}\!\left(-\frac{t}{\rho}\right).
\end{aligned}
$$

Trong `arrival_epoch_metrics()`, `states` liệt kê các trạng thái từ 0 đến $K$. `death_rate` lưu tốc độ hoàn tất từng trạng thái, `generator` là $Q_{\mathrm d}$, `between` là ma trận xác suất trong một khoảng đến, `transition` là $P$. Để giải bằng vector cột, `stationary_distribution()` chuyển vị phương trình cân bằng. `balance` và `rhs` lưu hệ tuyến tính sau khi thay một hàng bằng điều kiện chuẩn hóa. `pi` lưu phân bố dừng $\boldsymbol{\pi}^*$ và `busy` chọn các trạng thái buộc yêu cầu mới phải chờ.

$$
\begin{aligned}
\boldsymbol{\pi}^*P &= \boldsymbol{\pi}^*,\\
(P-I)^\mathsf{T}(\boldsymbol{\pi}^*)^\mathsf{T}
  &= \boldsymbol{0},\\
\sum_{j=0}^{K}\pi_j^* &= 1.
\end{aligned}
$$

### 5.3 `lab/experiment.py` — cấu hình, cầu nối ns-3 và thống kê

[`lab/experiment.py`](lab/experiment.py) định nghĩa hai dataclass chỉ đọc sau khi tạo. `Scenario(point_id, experiment, servers, lambda_per_minute, mu_per_minute, arrival_model, service_model)` mô tả một điểm. `SimulationSettings(warmup_arrivals, measurement_arrivals, replications, seed)` mô tả cách lấy mẫu. `META_COLUMNS` đặt tên các cột nhận dạng chung. Hai hàm khởi tạo dataclass do Python tự tạo rồi gọi `__post_init__()`.

| Hàm hoặc thuộc tính và dòng | Đầu vào | Xử lý và cơ sở | Đầu ra |
|---|---|---|---|
| [`throughput_mbps`, 29](lab/experiment.py#L29) | Tốc độ hoàn tất theo yêu cầu/s | Nhân `REQUEST_BYTES * 8` rồi chia $10^6$ như §2.6. | Mbps dùng cho lý thuyết và để kiểm tra số đo C++. |
| [`validate_rates`, 34](lab/experiment.py#L34) | $\lambda$, $\mu$, $c$ và `allow_zero=False`, với $\lambda$ và $\mu$ cùng đơn vị | Kiểm tra $c$ nguyên dương, $\mu$ hữu hạn dương, $\lambda$ hợp lệ và $\lambda<c\mu$. Nhánh cho phép $\lambda=0$ phục vụ công thức M/M/c. | Hoàn thành nếu hợp lệ hoặc `ValueError`. |
| [`Scenario.__post_init__`, 82](lab/experiment.py#L82) | `self` mới tạo | Kiểm tra tốc độ và số worker, thêm gợi ý theo tên phép quét khi sai, xác nhận cặp nguồn và phục vụ thuộc `QUEUE_MODELS`. | Giữ một Scenario hợp lệ hoặc báo lỗi. |
| [`Scenario.model`, 95](lab/experiment.py#L95) | `arrival_model`, `service_model` | Trả `mdc` khi phục vụ xác định, còn lại dùng ID nguồn cũ. | Khóa để chọn bộ giải và ghi đúng bảng. |
| [`Scenario.arrival_rate`, 100](lab/experiment.py#L100) | `self.lambda_per_minute` | Chia 60. | $\lambda$ theo yêu cầu/s. |
| [`Scenario.service_rate`, 105](lab/experiment.py#L105) | `self.mu_per_minute` | Chia 60. | $\mu$ theo yêu cầu/s/worker. |
| [`Scenario.rho`, 110](lab/experiment.py#L110) | $c$, $\lambda$, $\mu$ từ `self` | Tính tải trên mỗi worker theo §1.3. Đơn vị thời gian triệt tiêu. | Hệ số tải $\rho$. |
| [`Scenario.metadata`, 114](lab/experiment.py#L114) | `self` | Lấy thuộc tính theo `META_COLUMNS`, có cả $\rho$ tính từ property. | Dict nhận dạng cấu hình. |
| [`SimulationSettings.__post_init__`, 135](lab/experiment.py#L135) | Bốn thuộc tính mới tạo | Kiểm tra kiểu số nguyên, warmup không âm, số đo dương, tối thiểu hai lần lặp, seed hợp lệ và dung lượng bộ đếm 32 bit. | Giữ bộ mẫu hợp lệ hoặc báo lỗi. |
| [`SimulationSettings.replication_count`, 158](lab/experiment.py#L158) | ID mô hình | Lấy số lượt tương ứng từ cấu hình, hoặc dùng số lượt chung khi CLI ghi đè. | Số lượt cho một cấu hình. |
| [`scenarios`, 165](lab/experiment.py#L165) | Các giá trị cấu hình đã import | Sinh ID dạng `load_c…_r…_poisson/constant/mdc` và `servers_c…_poisson/constant/mdc` cho hai phép quét theo §2.2, kiểm tra ID trùng. | Danh sách `Scenario`. |
| [`ensure_dirs`, 198](lab/experiment.py#L198) | `output_dir` | Tạo đường dẫn gốc và năm thư mục đầu ra con. | `Path` tới thư mục kết quả. |
| [`save_rows`, 210](lab/experiment.py#L210) | `path, rows` | Tạo thư mục cha, lấy tiêu đề từ dict đầu, ghi CSV, từ chối bảng rỗng. | Một file CSV. |
| [`load_rows`, 228](lab/experiment.py#L228) | `path` | Kiểm tra file có tồn tại và dữ liệu không rỗng, đọc bằng `DictReader`. | Danh sách dict mà các giá trị được đọc ở dạng chuỗi. |
| [`make_seed`, 244](lab/experiment.py#L244) | `point_id, replication, base_seed` | Băm bộ ba thành 8 byte bằng BLAKE2b. Đưa số nguyên vào khoảng 1…2⁵¹−1. Kết quả phụ thuộc ID điểm và lần lặp, nên đổi thứ tự lưới không đổi run number đã gán. | Run number truyền vào `SetRun` của ns-3. |
| [`simulate_once`, 256](lab/experiment.py#L256) | `point, seed`, `settings`, binary và ba đường dẫn trace tùy chọn | Truyền `--arrivalModel`, `--serviceModel`, `--requestBytes` cùng $\lambda$ và $\mu$ theo giây với độ chính xác 17 chữ số, gọi `subprocess.run`, yêu cầu đúng một dòng dữ liệu CSV. Ép kiểu đếm sang int, nhãn sang chuỗi, số đo sang float. Kiểm tra phiên bản, engine, loại nguồn và loại phục vụ trả về. | Dict tham số lần chạy và chỉ tiêu ns-3. Có thể sinh CSV từng yêu cầu, CSV trạng thái hoặc XML. |
| [`summarize_replications`, 324](lab/experiment.py#L324) | `point, runs` | Dùng `statistics.mean/stdev` cho từng chỉ tiêu và lấy phân vị t từ SciPy để tính SE và hai cận theo §2.7. Tính tổng yêu cầu, tổng lượt chờ và thời lượng trung bình. | Một dòng thống kê cho một cấu hình. |

### 5.4 `mmc-queue.cc` — mô hình ns-3 theo từng hàm

[`mmc-queue.cc`](mmc-queue.cc) dùng các module ns-3 `core`, `network`, `internet`, `point-to-point` và `netanim`. `Ptr<T>` là kiểu con trỏ quản lý vòng đời đối tượng của ns-3. Hai lớp kế thừa `Application` để ns-3 gọi `StartApplication()` ở thời điểm cài đặt. `requestBytes` nhận số byte payload từ `REQUEST_BYTES` trong `config.py`, mặc định là 64 và `SERVER_PORT = 9000` là cổng nhận UDP.

#### Điểm vào và các API ns-3 xuất hiện trong mô hình

| Hàm | Đầu vào | Xử lý và đầu ra |
|---|---|---|
| [`main(int argc, char* argv[])`, dòng 357](mmc-queue.cc#L357) | `argc` là số đối số, `argv` là danh sách đối số CLI. Có $\lambda$, $\mu$ theo giây, $c$, warmup, số đo, seed/run, loại nguồn, quy luật phục vụ, số byte, link và đường dẫn trace. | `CommandLine` đọc tham số và chặn cấu hình bất ổn. Đặt RNG trước khi tạo biến ngẫu nhiên. `NodeContainer::Create(2)` tạo hai node. `PointToPointHelper::Install` gắn thiết bị và liên kết. `InternetStackHelper::Install` cài stack IPv4 với IPv6 tắt. `Ipv4AddressHelper::Assign` cấp địa chỉ. Gắn ứng dụng server trước rồi đến client, cùng mốc 0. Có thể bật PCAP hoặc NetAnim. `Simulator::Run` chạy hết sự kiện, `PrintResult` in CSV, `Simulator::Destroy` dọn trạng thái, rồi trả 0 khi thành công. |

`Socket::CreateSocket` tạo socket dựa trên UDP. Phía nguồn `Bind` và `Connect` để dùng địa chỉ/cổng đích đã chọn. Phía đích bind cổng 9000 và dùng `SetRecvCallback` để gọi `Receive` khi có gói. `TimestampTag` lưu thời gian gửi. `EnablePcapAll` bật bản ghi gói trên thiết bị khi chạy C++ với `--pcapPrefix`. Cờ `--animationFile` bật ghi XML, tọa độ hai node và các bộ đếm của ứng dụng.

#### `RequestSource` — phát đúng quá trình đến

| Hàm và dòng | Đầu vào | Xử lý và cơ sở | Đầu ra |
|---|---|---|---|
| [`Setup`, 38](mmc-queue.cc#L38) | `destination, lambda, total, arrivalModel` | Lưu địa chỉ, tổng số gói và nguồn. Dùng cùng khoảng đến trung bình cho hai nguồn. Khởi tạo `ExponentialRandomVariable` với tham số API `Mean` bằng $1/\lambda$, stream 0. | Nguồn sẵn sàng chọn khoảng phát. |
| [`GetSentCount`, 50](mmc-queue.cc#L50) | Trạng thái nội bộ `m_sent` | Đọc số gói đã gửi thành công. | Số nguyên dùng để kiểm tra ở server. |
| [`StartApplication`, 57](mmc-queue.cc#L57) | Node và địa chỉ đích đã cấu hình | Tạo socket, bind và connect. Gọi `NextInterval` rồi `Simulator::Schedule` cho lần gửi đầu. | Socket nguồn và sự kiện gửi đầu. |
| [`NextInterval`, 66](mmc-queue.cc#L66) | Loại nguồn, `m_fixedInterval` hoặc bộ lấy mẫu | Nguồn đều dùng khoảng cố định. Nguồn Poisson lấy mẫu khoảng mũ độc lập. Đổi khoảng sang `ns3::Time`. | Khoảng chờ tới lần gửi kế tiếp. |
| [`Send`, 72](mmc-queue.cc#L72) | Socket, đích và đồng hồ mô phỏng hiện tại | Tạo gói `requestBytes` byte, đóng dấu thời gian, gửi và kiểm tra số byte trả về. Tăng `m_sent` rồi lập lịch gửi lần sau nếu chưa đủ `m_total`. | Một gói UDP và, trừ lượt cuối, một sự kiện gửi mới. |

#### `QueueServer` — xếp hàng, phục vụ và đo

Một `Job` lưu `id` theo thứ tự nhận tại ứng dụng, `arrival` là mốc nhận, `start` là mốc bắt đầu, `service` là thời gian xử lý đã gán và `measured` cho biết có thuộc nhóm đo hay không. `m_queue` là deque giữ các job đang chờ, với `push_back` thêm vào cuối và `pop_front` bỏ đầu. `m_workers` và `m_busy` là $c$ và số slot bận. Các biến `m_areaQueue`, `m_areaBusy` giữ diện tích theo thời gian. `m_sumWait`, `m_sumService`, `m_sumResponse` giữ tổng theo job của nhóm đo.

| Hàm và dòng | Đầu vào | Xử lý và cơ sở | Đầu ra |
|---|---|---|---|
| [`SetAnimation`, 104](mmc-queue.cc#L104) | Con trỏ `AnimationInterface` | Tạo ba bộ đếm FIFO, worker bận và lượt hoàn tất. Gọi `RecordState` để ghi trạng thái đầu. | Bộ đếm và nhãn phục vụ phát lại XML. |
| [`Setup`, 116](mmc-queue.cc#L116) | `workers, mu, serviceModel, warmup, measured, traceFile, queueTrace` | Đặt ngân sách worker, mốc warmup và số đo. Dùng `ExponentialRandomVariable` với `Mean` bằng $1/\mu$ hoặc `ConstantRandomVariable` với `Constant` bằng $1/\mu$ theo `serviceModel`. Gán stream 1 cho đối tượng phục vụ. Mở và ghi tiêu đề các trace CSV nếu được yêu cầu. | Trạng thái ban đầu và file trace tùy chọn. |
| [`PrintResult`, 153](mmc-queue.cc#L153) | `sent`, tên `model` và toàn bộ bộ đếm đã đo | Kiểm tra gửi bằng nhận, đủ nhóm hoàn tất, trạng thái đã drain, thời lượng dương và phương trình bảo toàn. Tính chín chỉ tiêu ở §2.5–2.6 từ các tổng và số đếm. Tính phần dư Little `little_residual` như ví dụ ở §6.2. | Header và đúng một dòng CSV ra stdout. |
| [`StartApplication`, 199](mmc-queue.cc#L199) | Node đích và cổng 9000 | Tạo socket UDP bind mọi địa chỉ IPv4 cục bộ tại cổng đã định. Đăng ký callback nhận. | Socket sẵn sàng gọi `Receive`. |
| [`Integrate`, 209](mmc-queue.cc#L209) | `Now()`, `m_last`, độ dài hàng, số worker bận, cờ cửa sổ | Trong cửa sổ đo, cộng diện tích hình chữ nhật của mỗi trạng thái vào hai tích phân ở §2.4 **trước khi** cập nhật trạng thái. Luôn cập nhật mốc `m_last`. | Diện tích hàng và diện tích số worker bận tới sự kiện này. |
| [`Receive`, 221](mmc-queue.cc#L221) | Socket có gói mới | Rút gói, đọc timestamp, cập nhật `m_maxNetworkDelay`, tích phân trạng thái cũ. Tăng `m_received` và xác định có thuộc nhóm đo. Gán `job.service` từ biến phục vụ đã cấu hình. Nếu còn slot thì `StartJob`, nếu đầy thì enqueue và tăng bộ đếm chờ cho nhóm đo. | Tạo một job cho mỗi gói nhận và cập nhật trạng thái, cửa sổ đo, trace. |
| [`UpdateMeasurementWindow`, 254](mmc-queue.cc#L254) | Số gói nhận, cờ đo, đồng hồ và occupancy | Mở cửa sổ ngay sau khi tiếp nhận lượt warmup cuối, ghi $N(t_0)$. Đóng cửa sổ ngay sau khi tiếp nhận lượt đo cuối, ghi $N(t_1)$. Khi không có warmup, cửa sổ đã mở từ 0. | `m_start, m_end, m_nStart, m_nEnd` và cờ mở/đóng. |
| [`StartJob`, 273](mmc-queue.cc#L273) | Một `Job` đã đến, trực tiếp hoặc lấy từ FIFO | Tăng worker bận, lấy `Now()` làm `job.start`, lập lịch `Complete(job)` sau `job.service`. | Một slot bận và một sự kiện hoàn tất. |
| [`Complete`, 281](mmc-queue.cc#L281) | `Job` đã phục vụ hết thời gian | Tích phân trạng thái cũ, giải phóng một slot. Nếu cửa sổ đang mở thì đếm một lượt rời cho thông lượng. Nếu job thuộc nhóm đo thì cộng $t_{q,i}$, $T_i$ và $t_{s,i}$. Ghi trace nếu bật. Nếu FIFO có việc, lấy đầu hàng và gọi `StartJob`. | Cập nhật đếm, tổng thời gian, FIFO, worker, trace và có thể lập lịch lượt hoàn tất sau. |
| [`RecordState`, 312](mmc-queue.cc#L312) | Trạng thái hiện tại, file trace hoặc đối tượng animation nếu bật | Ghi thời gian, FIFO, số bận. Completed = số đã nhận − số đang chờ − số bận. Cập nhật nhãn server và đổi màu khi mọi worker bận. | Hàng CSV trạng thái hoặc cập nhật XML phục vụ quan sát. |

Ở cấp sự kiện, `Receive()` và `Complete()` tạo ra bước tăng và giảm của $N(t)$. Nếu worker đang bận hết và FIFO còn việc, một sự kiện `Complete()` giảm số trong hệ một đơn vị rồi lập tức chuyển yêu cầu đầu hàng vào worker vừa rảnh. Chuyển một yêu cầu từ FIFO sang phục vụ giữ nguyên $N(t)$. Đó là lý do hai đường $N_q(t)$ và $N_s(t)$ có thể đổi cùng lúc, còn $N(t)$ vẫn tuân theo bảo toàn.

#### Ba loại đầu ra quan sát C++

| Đầu ra | Cấu trúc |
|---|---|
| Stdout chuẩn | `engine, ns3_version, arrival_model, service_model`, 9 chỉ tiêu, số đếm nhóm và mạng, mốc/độ dài cửa sổ, hai phần dư. `arrivals` là số yêu cầu của nhóm đo. `generated_arrivals` được in từ tổng nhận sau khi đã kiểm tra bằng tổng gửi. |
| `--traceFile` | `id, measured, arrival_s, start_s, completion_s` cho cả warmup và nhóm đo. Dòng xuất theo thứ tự hoàn tất. Muốn kiểm tra FIFO, sắp theo ID rồi xét thứ tự **bắt đầu** phục vụ. |
| `--queueTrace`, `--animationFile`, `--pcapPrefix` | CSV trạng thái theo sự kiện, XML phát lại của NetAnim hoặc bản ghi gói PCAP. Python `simulate_once()` hỗ trợ ba đường dẫn CSV job, CSV trạng thái và XML. PCAP dùng cờ của C++ trực tiếp. |

### 5.5 `lab/report.py` — ghép bảng và kiểm chứng số đo

[`lab/report.py`](lab/report.py) nối chuẩn lý thuyết với số đo. `STAT_SUFFIXES` ánh xạ tên thống kê sang đuôi cột. `POINT_TOTALS` chứa bốn số tổng hợp đối chiếu với manifest. `PREFIX` chọn các cột chuẩn `theory`, `constant_theory` và `mdc_theory` của ba mô hình. Khi đọc hoặc vẽ, ghép theo ID cấu hình và theo bộ $c$, $\lambda$, $\mu$ trong từng thí nghiệm.

| Hàm và dòng | Đầu vào | Xử lý và cơ sở | Đầu ra |
|---|---|---|---|
| [`_check_matching_meta`, 31](lab/report.py#L31) | Hai dòng `row, other`, nhãn `key`, danh sách cột | So cột chữ bằng dấu bằng và cột số với dung sai tuyệt đối 10⁻¹⁰. | Hoàn thành nếu cùng cấu hình, hoặc lỗi chỉ tên điểm/cột. |
| [`_recorded_scenarios`, 47](lab/report.py#L47) | Manifest đã đọc từ JSON | Đọc cả quy luật phục vụ. Báo lỗi nếu thiếu thông tin này hoặc độ dài payload khác cấu hình. | Danh sách lưới lưu trong kết quả cũ. |
| [`_scenario_groups`, 67](lab/report.py#L67) | Tên thí nghiệm và danh sách điểm | Nhóm theo ($c$, $\lambda$, $\mu$) trong thí nghiệm, kiểm tra trùng và thiếu mô hình. | Các nhóm đủ ba hàng đợi ở cùng tham số. |
| [`_model_check`, 82](lab/report.py#L82) | Dòng so sánh, tên mô hình và chuẩn tương ứng | Tính sai số tuyệt đối, sai số tương đối % và kiểm tra chuẩn nằm giữa cận dưới và trên KTC. Quy ước mã trả sai số tương đối 0 nếu chuẩn bằng 0. | Bộ ba (sai số tuyệt đối, tương đối %, cờ trong KTC). |
| [`_comparison`, 94](lab/report.py#L94) | Dòng có chuẩn và số đo của ba mô hình | Gọi `_model_check` cho mỗi mô hình. Tính chênh lệch so với M/M/c và mức giảm `reduction_pct`, `mdc_reduction_pct` theo §2.7 khi mẫu số dương. | Các cột sai số, cờ trong KTC và mức giảm. |
| [`write_model_tables`, 112](lab/report.py#L112) | Thư mục gốc, dòng lý thuyết, tóm tắt mô phỏng tùy chọn | Chia theo `model`, sắp cột bảng mô phỏng theo schema chung. | Ba CSV lý thuyết, thêm ba CSV mô phỏng khi có `summaries`. |
| [`_index_model_table`, 131](lab/report.py#L131) | Đường dẫn bảng và tập điểm kỳ vọng | Đọc CSV, lấy khóa `point_id` và kiểm tra thiếu, trùng, thừa, sai metadata. | Dict ID → dòng CSV. |
| [`_read_simulation_tables`, 154](lab/report.py#L154) | Thư mục gốc và điểm đã ghi | Đọc ba bảng mô phỏng bằng `_index_model_table`. | Dict ID → dòng mô phỏng cho cả ba mô hình. |
| [`check_saved_grid`, 167](lab/report.py#L167) | Thư mục gốc và lưới cần chạy | Thử đọc bảng mô phỏng cũ theo lưới mới để phát hiện lệch trước khi ghi bảng lý thuyết. | Hoàn thành hoặc báo lỗi lưới. |
| [`_read_theory_tables`, 175](lab/report.py#L175) | Thư mục gốc và lưới đã lưu | Đọc ba bảng và đối chiếu ID cùng tham số. | Dòng lý thuyết theo ID. |
| [`_verify_theory`, 184](lab/report.py#L184) | Ba bảng lý thuyết và lưới đã lưu | Dùng lại bộ giải để tính chín chỉ tiêu và `sigma` của D/M/c. | Báo sai lệch theo tệp, ID và cột. |
| [`_comparison_rows`, 199](lab/report.py#L199) | Gốc kết quả, một thí nghiệm và danh sách điểm | Nối ba chuẩn và ba nhóm thống kê cho mỗi chỉ tiêu tại cùng một điểm. Chỉ tính sai số cho bốn chỉ tiêu chính. | Danh sách dict dạng chuỗi dùng để vẽ và báo cáo. |
| [`read_experiment`, 223](lab/report.py#L223) | Gốc kết quả, tên thí nghiệm, `points` tùy chọn | Mặc định đọc lưới từ manifest nếu có, nếu không dùng lưới hiện tại. Gọi `_comparison_rows`. | Một bảng ghép cho thí nghiệm được chọn. |
| [`_same_number`, 246](lab/report.py#L246) | Số lưu `stored`, số tính lại và nhãn | Ép kiểu và kiểm tra hữu hạn, so với dung sai tương đối 10⁻¹⁰ và tuyệt đối 10⁻¹². | Hoàn thành hoặc báo `raw/summary mismatch`. |
| [`_verify_replications_match`, 253](lab/report.py#L253) | Danh sách lượt chạy thô và dict tóm tắt | Kiểm tra tập ID, chỉ số lần lặp và seed, engine, phiên bản, cấu hình, số gói, bảo toàn và các quan hệ của xác suất chờ, số yêu cầu và thời gian trung bình theo §2.4–2.5. Kiểm tra hai cột thông lượng từ số lượt hoàn tất và thời lượng đo, đối chiếu thời gian phục vụ M/D/c với $1/\mu$. Tính lại mean, std, SE, KTC và tổng từ raw. U ở đây là tỷ lệ bận. | Hoàn thành nếu bảng thô nhất quán hoặc báo lỗi ở điều kiện vi phạm. |
| [`_waited_arrivals`, 332](lab/report.py#L332) | Các dòng mô phỏng đã tóm tắt | Dựng khóa gồm thí nghiệm, $c$, $\lambda$ làm tròn và mô hình. | Dict khóa → tổng yêu cầu chờ qua các lần lặp. |
| [`_waits`, 338](lab/report.py#L338) | Dict tổng lượt chờ, dòng so sánh, tên mô hình | Tra khóa của điểm và mô hình đang xét. | Số lượt phải chờ của nhóm mô phỏng. |
| [`_validation_result`, 343](lab/report.py#L343) | `runs, simulated, rows, waited` | Cộng số mẫu, tìm trễ mạng lớn nhất, đếm lý thuyết trong KTC, tìm điểm ít lượt chờ và tính sai số tương đối trung bình theo hai tập điểm. | Dict kết quả cho mục `validation` trong manifest. |
| [`_percent`, 388](lab/report.py#L388) | Một số hoặc `None` | Định dạng phần trăm với ba chữ số thập phân, hoặc dấu gạch nếu không có điểm hợp lệ cho thống kê. | Chuỗi đưa vào Markdown. |
| [`_write_summary`, 393](lab/report.py#L393) | Gốc, kết quả kiểm chứng, dòng mô phỏng, dòng so sánh và lượt chờ | Tạo đầu báo cáo, bảng sai số, thông tin điểm hiếm. Ghép các bảng D/M/1, M/D/1 và so sánh ba mô hình. | Ghi `results/summary.md`. |
| [`_dm1_section`, 447](lab/report.py#L447) | Gốc, các dòng so sánh | Lọc $c=1$ trong `load_sweep`, tra cột `sigma` chứa $\alpha$, đưa xác suất chờ và thời gian chờ trung bình của D/M/1 cùng số đo và KTC vào bảng. Giá trị lý thuyết lấy từ bảng đã tính, với công thức đóng được kiểm tra trong test. | Danh sách dòng Markdown, rỗng nếu lưới thiếu $c=1$. |
| [`_md1_section`, 478](lab/report.py#L478) | Các dòng so sánh | Tại $c=1$, đối chiếu công thức M/D/1, nghiệm xích, trung bình ns-3 và KTC. | Bảng Markdown nếu có điểm một worker. |
| [`_comparison_section`, 497](lab/report.py#L497) | Dòng so sánh và dòng mô phỏng | Ghép các cặp lý thuyết và trung bình đo cho $T_q$ của ba mô hình, lập bảng Mbps theo số worker. | Hai bảng Markdown và liên kết tới đồ thị. |
| [`run_validation`, 532](lab/report.py#L532) | Thư mục đầu ra đã có dữ liệu | Khôi phục lưới, tính lại chuẩn cho ba mô hình, kiểm tra các bảng lý thuyết và tính lại thống kê từ dữ liệu gốc. Chỉ lưu kết quả sau khi cả hai phép kiểm tra đều đạt. | Trả dict kiểm chứng, cập nhật JSON và `summary.md`. |

### 5.6 `visualize.py` — vẽ hình và tạo demo

[`visualize.py`](visualize.py) định nghĩa bốn ô trong `PANELS` và năm ô trong `EXTRA_PANELS`. Thứ tự hiển thị được quy định ở đây, nên hai loại thông lượng đứng cạnh nhau ở hàng cuối. `SHARED_THEORY` gồm mức sử dụng, hai loại thông lượng và thời gian phục vụ.

| Hàm và dòng | Đầu vào | Xử lý và đầu ra |
|---|---|---|
| [`new_figure`, 38](visualize.py#L38) | Tiêu đề, chú thích, kích thước | Tạo khung 2 × 2 hoặc 3 × 3, đặt màu nền và lưới. |
| [`save_figure`, 56](visualize.py#L56) | Figure, ký hiệu chú giải và đường dẫn | Đặt chú giải chung, ghi PNG 160 dpi rồi đóng hình. |
| [`finish_axes`, 71](visualize.py#L71) | Trục, mô tả ô, hoành độ và loại thí nghiệm | Đặt đơn vị, nhãn và vạch chia. Hình 11 dùng phần trăm tải, Hình 12 dùng số worker. |
| [`plot_series`, 96](visualize.py#L96) | Các dòng cùng chỉ tiêu, mô hình, màu và kiểu vẽ | Vẽ đường lý thuyết, trung bình ns-3 hoặc cả hai, tùy loại hình. |
| [`plot_model_group`, 110](visualize.py#L110) | Thư mục, dòng theo tải, loại hình và mô hình | Vẽ Hình 1–9 theo mỗi mô hình và mỗi phương pháp. Với `kind="compare"`, vẽ Hình 10, màu theo $c$ và kiểu nét theo mô hình. |
| [`plot_experiment`, 150](visualize.py#L150) | Thí nghiệm, thư mục và tên PNG | Vẽ Hình 11 ở $c=4$ hoặc số worker gần 4 nhất nếu thay lưới. Hình 12 dùng mọi điểm tại $\lambda$ cố định và có đường ngưỡng xác suất chờ. |
| [`make_all_figures`, 195](visualize.py#L195) | Thư mục chứa kết quả | Vẽ ba hình so sánh và ba hình riêng cho mỗi mô hình. Trả danh sách 12 đường dẫn PNG. |
| [`generate_animation`, 208](visualize.py#L208) | Mô hình, $c$, $\rho$, số lượt, run và seed | Tra `QUEUE_MODELS` để chọn cả quy luật đến và phục vụ. Chạy một lượt ngắn không warmup rồi ghi `animation/<model>.xml`. |
| [`main`, 235](visualize.py#L235) | Cờ CLI, gồm `--model`, `--rho` và `--no-open` | Tạo XML rồi mở NetAnim nếu người chạy yêu cầu. Tên cũ `--arrival-model` vẫn được chấp nhận. |

### 5.7 `lab/build.py` — dựng phần mềm mô phỏng

[`lab/build.py`](lab/build.py) giữ đường dẫn và phiên bản cố định. Build biến mã C++ thành chương trình mà Python có thể gọi riêng. Bước này xác định engine và khả năng tái lập phần mềm. Các công thức nằm ở các module phân tích và đo.

| Hàm và dòng | Đầu vào | Xử lý | Đầu ra |
|---|---|---|---|
| [`_prepare_ns3`, 31](lab/build.py#L31) | Các hằng `NS3_DIR, SOURCE_URL, ARCHIVE_SHA256, SOURCE_FILE` và môi trường build | Kiểm tra cmake, g++ và make. Khi thiếu ns-3, tải bản 3.41, kiểm SHA-256, giải nén. Tạo symlink ở scratch trỏ tới mã C++ của project. Nếu có một file scratch khác nội dung thì báo lỗi. | Cây ns-3 chuẩn bị xong và symlink nguồn. |
| [`build_ns3`, 63](lab/build.py#L63) | Môi trường và cây dependency | Gọi `_prepare_ns3`, cấu hình release với các module cần dùng nếu chưa có cache, gọi runner build target `mmc-queue`, xác minh file thực thi. | Đường dẫn binary. |
| [`ns3_binary`, 85](lab/build.py#L85) | Đường dẫn binary, symlink và mốc sửa C++ | Dựng lại khi thiếu binary/link/cây ns-3 hoặc mã C++ mới hơn binary. Trường hợp còn dùng được thì lấy binary đã có. | Đường dẫn binary cho `simulate_once`. |
| [`build_netanim`, 100](lab/build.py#L100) | Công cụ hệ thống, cây NetAnim 3.109 và Qt 5 | Nếu thiếu source thì clone từ upstream. Dùng qmake cài sẵn hoặc tải và giải nén gói Qt phát triển vào `.deps/`. Build viewer rồi ghi launcher vào menu ứng dụng người dùng. | Viewer NetAnim và launcher tùy chọn. |

### 5.8 `tests/test_queue.py` — mỗi kiểm thử bảo vệ điều gì?

[`tests/test_queue.py`](tests/test_queue.py) chứa lớp `QueueTests`. Runner của `unittest` tự gọi các phương thức `test_…(self)`. Đầu vào trong bảng là bộ dữ liệu hoặc điều kiện tự dựng trong mỗi test. Đầu ra chung là **đạt** khi các lệnh assert đều đúng, hoặc báo lỗi khi có sai khác. Một số test tạo tệp tạm để đối chiếu trace và kết quả.

| Kiểm thử và dòng | Đầu vào và hành vi được kiểm tra |
|---|---|
| [`test_exercise_3_3`, 29](tests/test_queue.py#L29) | Bộ tham số Bài 3.3. So Erlang C và các chỉ tiêu $N_q$, $T_q$, $T$ với kết quả ở §3.1. |
| [`test_one_worker`, 37](tests/test_queue.py#L37) | M/M/1 với tốc độ đến 0,8 và tốc độ phục vụ 1. Kiểm xác suất chờ, số yêu cầu chờ và thời gian trong hệ theo §1.5. |
| [`test_dm1_matches_kulkarni_closed_form`, 44](tests/test_queue.py#L44) | Nhiều mức tải với một worker. Kiểm nghiệm $\alpha$, xác suất chờ và thời gian chờ theo công thức D/M/1 ở §1.6. |
| [`test_md1_matches_closed_form`, 57](tests/test_queue.py#L57) | Kiểm tra $p(t_q>0)=\rho$ và $T_q$ dạng đóng của M/D/1 trên lưới tải. Kiểm tra từ chối hệ không ổn định. |
| [`test_mdc_exercise_and_throughput`, 68](tests/test_queue.py#L68) | Kiểm tra bốn chuẩn của M/D/4 theo Bài 3.3, Mbps của cả ba mô hình và việc từ chối cặp D/D/c ngoài phạm vi. |
| [`test_arrival_epoch_chain_reproduces_erlang_c`, 82](tests/test_queue.py#L82) | Cho xích khoảng đến mũ ở vài tổ hợp số worker và tải. Kiểm tỷ số đuôi bằng hệ số tải và các chỉ tiêu chính trùng với Erlang C. |
| [`test_dmc_waiting_structure`, 93](tests/test_queue.py#L93) | Lưới với 2, 4 hoặc 8 worker. Kiểm thời gian chờ từ tổng trạng thái trùng với công thức đuôi ở §1.6 và nhỏ hơn M/M/c tại các điểm thử. Kiểm báo lỗi khi tải bằng 1. |
| [`test_invalid_and_unstable_parameters`, 106](tests/test_queue.py#L106) | Tốc độ, $c$ hoặc seed sai, gồm trường hợp $\lambda=c\mu$. Kiểm các hàm báo lỗi như dự kiến. |
| [`test_ns3_trace_fifo_parallelism_warmup_and_drain`, 115](tests/test_queue.py#L115) | M/M/2 có 30 lượt warmup và 500 lượt đo. Đọc trace job, kiểm đếm, FIFO theo mốc bắt đầu, tối đa hai worker chạy, dựng lại diện tích bằng giao thời gian với cửa sổ đo, xác nhận có drain. |
| [`test_ns3_matches_known_theory`, 161](tests/test_queue.py#L161) | Một lượt M/M/c dài ở Bài 3.3. Kiểm $p(t_q>0)$, $T_q$, $T$ nằm trong các dung sai phép thử so với Erlang C. |
| [`test_ns3_constant_arrivals_match_dmc_theory`, 170](tests/test_queue.py#L170) | Một lượt D/M/c dài với cùng tốc độ. Kiểm $p(t_q>0)$, $T_q$, $T$ theo chuẩn xích tại lượt đến và dung sai của test. |
| [`test_ns3_mdc_service_and_payload`, 179](tests/test_queue.py#L179) | Kiểm tra 2.050 mốc phục vụ M/D/4 trong trace, sự biến thiên khoảng đến, số bit hoàn tất trong cửa sổ và một lượt dài so với chuẩn. |
| [`test_netanim_observes_queue_without_changing_results`, 200](tests/test_queue.py#L200) | Mỗi mô hình chạy hai lần cùng seed/run, một lần có XML. So hai dict số liệu, kiểm hai node và bộ đếm cuối FIFO = Busy = 0, Completed = 200. |
| [`test_default_scope_and_sample_count`, 223](tests/test_queue.py#L223) | Cấu hình mặc định. Kiểm 135 điểm, số lượt lặp 5/5/32, 100.000 mẫu/lượt, 189 triệu mẫu và số điểm theo từng mô hình và thí nghiệm. |
| [`test_constant_arrivals_fifo_and_state_trace`, 240](tests/test_queue.py#L240) | Lượt D/M/2 có CSV job và CSV trạng thái. So khoảng đến với $\frac{1}{\lambda}$ đến sai số nanosecond, kiểm FIFO, số worker và dựng lại $N_q$, $T_q$. |
| [`test_poisson_intervals_are_not_constant`, 270](tests/test_queue.py#L270) | Trace Poisson 5.000 lượt. So khoảng cách trung bình với $\frac{1}{\lambda}$ và hệ số biến thiên (độ lệch chuẩn chia trung bình) với 1. |
| [`test_each_source_uses_its_own_theory`, 282](tests/test_queue.py#L282) | Điểm nguồn đều và một tên nguồn không hợp lệ. Kiểm chuẩn D/M/c được chọn, xác suất chờ khác M/M/c tại điểm thử và tên sai bị từ chối. |
| [`test_reproducibility`, 293](tests/test_queue.py#L293) | Cùng seed/run cho từng mô hình và một chỉ số lặp khác. Kiểm lượt lặp lại cho cùng kết quả, chỉ số khác cho run number khác trong ca thử. |
| [`test_compact_pipeline_for_three_models`, 302](tests/test_queue.py#L302) | Chạy toàn pipeline với 20 warmup, 1.000 mẫu và 5 lần lặp trên cả lưới. Kiểm đủ 24 đầu ra, XML, 405 dòng ghép, so chuẩn riêng và phát hiện sai lệch được chèn vào bảng lý thuyết hoặc bảng mô phỏng. |
| [`test_student_t_interval`, 381](tests/test_queue.py#L381) | Dãy mẫu 1, 2, 3, 4, 5. Kiểm trung bình 3, độ lệch chuẩn √2,5 và cận dưới KTC xấp xỉ 1,0367568385. |
| [`test_raw_summary_and_duplicate_seed_guards`, 392](tests/test_queue.py#L392) | Một nhóm lượt chạy hợp lệ và các biến thể sửa raw hoặc summary. Kiểm từ chối lượt lặp trùng, sai số đếm, sai engine, sai thông lượng Mbps và sai cột thống kê. |

<a id="bao-ve"></a>

## 6. Hướng dẫn đối chiếu và bảo vệ

### 6.1 Từ câu hỏi của giảng viên đến đúng vị trí trong mã

| Câu hỏi | Chỗ đọc trong mã | Bằng chứng nên mở |
|---|---|---|
| Cái gì thay đổi giữa ba mô hình? | `QUEUE_MODELS` trong [cấu hình](config.py), `Scenario.model`, `NextInterval()` và `QueueServer::Setup()`. | Bảng ở §2.1 và hai cột `arrival_model`, `service_model` trong CSV. |
| Vì sao phải chờ dù FIFO đang rỗng? | `Receive()` xét `m_busy < m_workers`. Nếu mọi worker bận, nó đưa yêu cầu vào cuối FIFO. | Trạng thái $j=c$ ở §1.7.3 và ô xác suất chờ của Hình 10. |
| Ba chuẩn lý thuyết từ đâu? | [`mmc_metrics()`](lab/theory.py#L63), [`dmc_metrics()`](lab/theory.py#L150), [`mdc_metrics()`](lab/theory.py#L158). | Hình 7–9 và hai bảng kiểm tra một worker trong [báo cáo tự động](results/summary.md). |
| M/D/c có phục vụ đúng 1,5 s không? | [`QueueServer::Setup()`](mmc-queue.cc#L116) đặt `ConstantRandomVariable`. [`StartJob()`](mmc-queue.cc#L273) hẹn hoàn tất sau `job.service`. | [Kiểm thử trace M/D/c](tests/test_queue.py#L179) kiểm tra từng hiệu `completion_s - start_s`. |
| $N_q$ được tính độc lập với công thức Little thế nào? | [`Integrate()`](mmc-queue.cc#L209) tích phân độ dài hàng trước khi cập nhật. `Complete()` cộng thời gian từng yêu cầu. | Đối chiếu `avg_queue` với `avg_wait_s` và kiểm tra cửa sổ đo trong §2.4. |
| Tính tốc độ hoàn tất bằng số đếm nào? | [`UpdateMeasurementWindow()`](mmc-queue.cc#L254), [`Complete()`](mmc-queue.cc#L281), [`PrintResult()`](mmc-queue.cc#L153). | Hai ô đầu hàng dưới của Hình 11–12 và phép tính ở §6.2. |
| Số liệu có tái lập được không? | `make_seed()` gán số run từ ID và chỉ số lặp. `summarize_replications()` và `run_validation()` đọc và kiểm lại các lần lặp. | [Dữ liệu thô](results/raw/replications.csv), [manifest](results/raw/run_info.json) và các cột KTC. |

<a id="dong-tho"></a>

### 6.2 Tự tính lại M/D/4 từ một dòng thô

**Bước 1. Chọn đúng thí nghiệm.** Mở [bảng lý thuyết M/D/c](results/analytical/MDc.csv), tìm `servers_c4_mdc`. Tốc độ đến là 120 yêu cầu/phút, mỗi worker phục vụ 40 yêu cầu/phút, $c=4$. $D=1{,}5$ s, $\rho=0{,}75$ và $T_q$ lý thuyết là 0,400442 s. ID `load_c4_r750_mdc` có cùng tốc độ nhưng thuộc phép quét tải.

**Bước 2. Kiểm số đếm.** Trong [dữ liệu thô](results/raw/replications.csv), lọc `point_id=servers_c4_mdc` và `replication=0`. Seed gốc là 2026. Trường `seed` lưu số run 1990590637745131 của lần này.

| Cột | Giá trị | Dùng để kiểm tra |
|---|---:|---|
| `network_sent` và `network_received` | 105.000 mỗi cột | Số gói gửi và nhận, gồm khởi động |
| `arrivals` và `cohort_completed` | 100.000 mỗi cột | Mọi yêu cầu thuộc nhóm đo đã hoàn tất sau khi xử lý hết hàng |
| `waited_arrivals` | 48.432 | Xác suất phải chờ |
| `number_at_start` và `number_at_end` | 5 và 9 | Chênh lệch số yêu cầu còn trong hệ |
| `departures_in_window` | 99.996 | Số việc thực sự hoàn tất trong cửa sổ |
| `measurement_s` | 50.164,899140109 s | Thời lượng mô phỏng dùng cho cả hai đơn vị throughput |

Bảo toàn cho $100\,000-99\,996=9-5=4$. Cửa sổ đóng khi còn chín yêu cầu, trong khi lúc mở đã có năm yêu cầu. Vì thế chênh lệch bốn lượt chính là mức tăng số yêu cầu còn trong hệ. Không có căn cứ coi bốn lượt đó là mất gói.

**Bước 3. Tính các chỉ tiêu của lần chạy này.**

$$
\begin{aligned}
\widehat p(t_q>0)&=\frac{48\,432}{100\,000}=48{,}432\%,\\
\widehat\lambda_{\rm out}
  &=\frac{99\,996}{50\,164{,}899140109}
    \simeq1{,}993345979\ \text{yêu cầu/s},\\
\widehat R_{\rm Mbps}
  &=\frac{99\,996\times64\times8}{50\,164{,}899140109\times10^6}
    \simeq0{,}001020593\ \mathrm{Mbps},\\
\widehat T&=0{,}382841+1{,}500000=1{,}882841\ \mathrm{s}.
\end{aligned}
$$

Ở dòng này, `avg_queue` bằng 0,763087 và `utilization` bằng 0,747509. Do đó $\widehat N=\widehat N_q+4\widehat U\approx3{,}753123$ yêu cầu. Phần dư `little_residual` là $\widehat N-\widehat\lambda_{\rm out}\widehat T\approx-3{,}06\times10^{-5}$ yêu cầu. Phần dư nhỏ xuất hiện do biên của nhóm đo và cửa sổ thời gian. Trong khi đó, `flow_residual` phải bằng đúng 0 vì chỉ dùng các số đếm nguyên.

**Bước 4. Từ 32 dòng thô tới một điểm trên Hình 12.** Giữ ID và bỏ bộ lọc `replication=0`. Bảng hiển thị năm dòng đầu để minh họa. Khi tính thống kê, dùng toàn bộ 32 dòng có chỉ số lặp từ 0 đến 31.

| `replication` | $T_q$ (s) | Throughput (Mbps) |
|---:|---:|---:|
| 0 | 0,382841 | 0,001020593 |
| 1 | 0,392150 | 0,001018758 |
| 2 | 0,395522 | 0,001020059 |
| 3 | 0,393135 | 0,001027112 |
| 4 | 0,392124 | 0,001024799 |
| **Trung bình, 32 lượt** | **0,399783** | **0,001023961** |

Dùng các số chưa làm tròn và công thức §2.7, ta được KTC 95% cho thời gian chờ [0,395892 – 0,403675] s và cho thông lượng [0,001022610 – 0,001025312] Mbps. Hai khoảng lần lượt chứa giá trị lý thuyết 0,400442 s và 0,001024 Mbps. Đối chiếu với [dòng `servers_c4_mdc` trong bảng mô phỏng](results/simulation/MDc.csv).

Có thể làm lại phép tính với `servers_c4_poisson`, `replication=0`. Dòng đó có 99.998 lượt hoàn tất trong 49.772,088695 s, tương ứng 2,009118 yêu cầu/s hay 0,001028668 Mbps. Số yêu cầu đo vẫn là 100.000. Chính sự khác nhau của thời lượng và trạng thái hai biên làm cho hai tốc độ đo không trùng khít.

### 6.3 Kiểm tra khi trình bày trực tiếp

**Nếu chỉ có vài phút**, mở sẵn [Hình 10](results/figures/compare_models.png), [Hình 11](results/figures/traffic_intensity.png), [Hình 12](results/figures/number_of_servers.png) và [bảng tổng hợp](results/summary.md). Có thể tính lại ba chuẩn Bài 3.3 ngay tại terminal bằng các hàm dự án mà không ghi đè bảng kết quả.

```bash
cd /home/thanhcong/Documents/CSKTM/CSKTM-mmc-queue-2026.1
.venv/bin/python - <<'PY'
from main import mmc_metrics, dmc_metrics, mdc_metrics

for name, solve in [("M/M/4", mmc_metrics), ("D/M/4", dmc_metrics), ("M/D/4", mdc_metrics)]:
    result = solve(120 / 60, 40 / 60, 4)
    print(name, f"P(wait)={result['wait_prob']:.2%}",
          f"Tq={result['avg_wait_s']:.6f} s",
          f"Throughput={result['throughput_mbps']:.6f} Mbps")
PY
```

**Nếu muốn chạy thử ns-3**, dùng thư mục riêng cho bộ mẫu rút gọn. Các hình sẽ dao động nhiều hơn bộ chính vì mỗi lượt chỉ đo 1.000 yêu cầu. Dùng bộ chính để bảo vệ các con số ở §3.

```bash
demo_output=$(mktemp -d /tmp/csktm-report-demo-XXXXXX)
.venv/bin/python main.py --warmup 100 --n 1000 --reps 3 --output "$demo_output"
.venv/bin/python main.py --only validate --output "$demo_output"
.venv/bin/python main.py --only plot --output "$demo_output"
.venv/bin/python -m unittest discover -s tests -v
```

| Muốn thực hiện | Lệnh trong thư mục dự án |
|---|---|
| Chạy đầy đủ, cập nhật bộ kết quả mặc định | `.venv/bin/python main.py` |
| Chỉ tính chuẩn lý thuyết | `.venv/bin/python main.py --only analytical` |
| Mô phỏng và lưu dữ liệu, sau đó có thể kiểm chứng và vẽ riêng | `.venv/bin/python main.py --only sim` |
| Tính lại chuẩn, kiểm chứng và vẽ với số đo đã lưu cùng lưới | `.venv/bin/python main.py --skip-sim` |
| Tạo XML M/D/c và mở NetAnim | `.venv/bin/python visualize.py --model mdc` |
| Chỉ tạo XML, không mở cửa sổ | `.venv/bin/python visualize.py --model mdc --no-open` |

Thay `mdc` bằng `poisson` hoặc `constant` để xem hai mô hình khác. Lệnh trực tiếp của `visualize.py` ghi XML vào thư mục mặc định trong [cấu hình](config.py). Dùng `--output` với `main.py` nếu muốn lưu riêng một lần thử. Báo cáo này mô tả bộ số mặc định hiện có. Chương trình chỉ tự sinh [`results/summary.md`](results/summary.md) và các tệp kết quả, nên khi thay cấu hình cần đối chiếu lại các con số dùng trên slide.

Để tái lập bộ 1.890 lượt, giữ `QUICK_RUN = False`, dùng `DEFAULT_REPLICATIONS` theo từng mô hình và chạy `python main.py` với giá trị mặc định. Dùng `--only validate` để kiểm tra các CSV hiện có bằng phép tính lại lý thuyết và thống kê.

### 6.4 Dàn ý nói trong khoảng ba phút

1. **Câu hỏi nghiên cứu, 20 giây.** “Nhóm em dùng một FIFO chung trước bốn worker. Ở cùng tốc độ đến và tốc độ phục vụ trung bình, nhóm thay lần lượt độ biến thiên của khoảng đến và của thời gian phục vụ để xem cái nào làm giảm chờ.”
2. **Cách tính, 40 giây.** “M/M/c dùng Erlang C. D/M/c được quan sát ngay trước từng lượt đến. M/D/c được quan sát sau mỗi khoảng 1,5 giây. Việc đang chạy đầu khoảng sẽ xong, việc mới bắt đầu trong khoảng chưa thể xong. Vì vậy số còn lại là phần vượt quá bốn worker cộng số lượt mới đến.” Có thể minh họa $6-4+3=5$.
3. **Cách đo, 30 giây.** “Một gói UDP mang 64 byte. Server ghi mốc đến, bắt đầu và hoàn tất. Thời gian chờ tính theo từng yêu cầu. Thông lượng lấy số hoàn tất trong cửa sổ nhân 512 bit rồi chia cho thời gian và một triệu.” Mở dòng thô ở §6.2 nếu cần.
4. **Kết quả, 50 giây.** “Ở Bài 3.3, ba thời gian chờ lý thuyết lần lượt là 0,764, 0,249 và 0,400 giây. M/D/4 có xác suất phải chờ gần M/M/4 nhưng mỗi lần chờ ngắn hơn. Trên Hình 11, tăng tải từ 90% lên 95% làm thời gian chờ hơn gấp đôi ở cả ba mô hình.”
5. **Quyết định và giới hạn, 40 giây.** “Nếu yêu cầu dưới 10% lượt phải chờ tại 120 yêu cầu/phút, lý thuyết cần 6, 5 và 6 worker. Với M/M/c, sáu worker còn sát ngưỡng trong mô phỏng. Thông lượng vẫn xấp xỉ 0,001024 Mbps vì đầu vào giữ nguyên. Đồ án chưa đo thời gian điều tiết nguồn hay độ trễ phản hồi về client.”

### 6.5 Câu hỏi phản biện thường gặp

| Câu hỏi | Câu trả lời ngắn |
|---|---|
| M/D/c có phải D/M/c viết ngược? | Vị trí chữ D quyết định điều gì được cố định. D/M/c cố định khoảng đến. M/D/c cố định thời gian phục vụ. Hệ quả là hai xích quan sát tại hai loại mốc khác nhau. |
| Vì sao không dùng Erlang C rồi chia đôi $T_q$? | Đẳng thức chia đôi xuất phát từ M/G/1 với một worker. Với bốn worker, chia đôi cho 0,382075 s, trong khi xích M/D/4 cho 0,400442 s. |
| Vì sao M/D/c dùng PASTA còn D/M/c thì không? | PASTA cần dòng đến Poisson độc lập với trạng thái trước lượt đến. M/D/c có nguồn này. D/M/c có lịch đến cố định nên phải xét phân bố ngay trước lượt đến. |
| Có phải cứ 1,5 giây bốn worker cùng hoàn tất một đợt? | Mỗi worker hoàn tất sau 1,5 giây kể từ lúc bắt đầu việc của mình. Bước quan sát của lý thuyết giúp đếm những việc đã xong mà không buộc worker đồng bộ. |
| Vì sao không dùng luôn số yêu cầu đang chờ để tính $p(t_q>0)$? | Khi mọi worker bận và FIFO trống, người tới vẫn phải chờ. Phải xét số trong hệ ngay trước lúc đến hoặc đếm số lượt thực sự vào FIFO. |
| Vì sao tải 75% lại có xác suất chờ gần 51% ở M/M/4? | 75% là tỷ phần năng lực được dùng, tương ứng ba trong bốn worker bận trung bình. 51% là xác suất một lượt mới gặp đủ bốn worker bận. |
| Cắt xích ở 74 có biến M/D/4/∞ thành hàng hữu hạn không? | 74 là chỉ số cắt khi giải số tại tải 75%. Cột cuối gộp xác suất đuôi. Mô phỏng vẫn đưa mọi yêu cầu chưa được phục vụ vào FIFO. |
| Sao gói đều 64 byte mà M/M/c vẫn có thời gian phục vụ khác nhau? | Dự án tách công truyền qua link khỏi công xử lý tại server. Kích thước gói quyết định số bit tính throughput. Biến `service_model` quyết định thời gian chiếm worker. |
| Vì sao link 1 Gbit/s mà throughput chỉ 0,001024 Mbps? | Mỗi giây trung bình chỉ có hai yêu cầu, mỗi yêu cầu mang 512 bit dữ liệu. 1 Gbit/s là tốc độ danh định của link. Phép đo ở đây kết thúc tại ứng dụng server. |
| KTC không chứa chuẩn có chứng minh mô phỏng sai không? | Một điểm riêng lẻ chưa đủ. Kiểm lại đơn vị, ID, warmup, dãy run và các điều kiện bảo toàn. Nếu sai khác lặp lại có hệ thống, tăng số lần chạy và kiểm tra giả thiết. Xem trường hợp tải 95% ở Hình 11. |
| Có thể nói D/M/c luôn tốt nhất không? | Trong lưới hiện tại, D/M/c cho $T_q$ lý thuyết thấp nhất. Ở hệ thật cần tính thêm chi phí và thời gian để điều tiết nguồn, đồng thời kiểm tra xem giả thiết đến đều có khả thi hay không. |
| Vì sao cần cả kiểm thử và đối chiếu thống kê? | Kiểm thử trace xác nhận từng sự kiện, FIFO, thời gian phục vụ và phép đếm. Đối chiếu thống kê đánh giá trung bình qua nhiều lần chạy so với chuẩn dài hạn. Hai việc phát hiện các loại sai khác khác nhau. |

<a id="tai-lieu"></a>

## 7. Tài liệu tham chiếu

1. *Fundamentals of Data Communications*, Chương 1, slide 7–11, bài toán tài nguyên và hiệu năng mạng. [01-Introduction.pdf](../Lecturer/01-Introduction.pdf#page=7)
2. *Fundamentals of Data Communications*, Chương 2, slide 7–21, 25–30 và 35–48, mô hình hóa, xác suất, phân phối và quá trình Poisson. [02-System modeling-Random processes.pdf](../Lecturer/02-System%20modeling-Random%20processes.pdf#page=7)
3. *Fundamentals of Data Communications*, Chương 3, slide 4–16, 26–35, 44–51, 62–90 và Bài 3.3 slide 93, hệ phục vụ, Little, sinh–tử, Erlang C, mạng hàng đợi và độ trễ truyền gói. [03-Queueing Theory.pdf](../Lecturer/03-Queueing%20Theory.pdf#page=4)
4. *Fundamentals of Data Communications*, Chương 4, slide 4, 6–7, 15–16, đồ thị và bài toán định tuyến. [04-Routing.pdf](../Lecturer/04-Routing.pdf#page=4)
5. V. G. Kulkarni, *Modeling and Analysis of Stochastic Systems*, ấn bản 2, §7.2 về trung bình theo thời gian và tại biến cố, §7.3.3 về M/M/s, §7.6.2 về G/M/1. Trang sách 317–320 là trang 340–343 trong file PDF được cung cấp. [Giáo trình Kulkarni](../Lecturer/Modeling%20and%20Analysis%20of%20Stochastic%20Systems%202nd%20Edition%20Kulkarni.pdf#page=340)
6. Tài liệu ns-3 đúng phiên bản 3.41. [Events and Simulator](https://github.com/nsnam/ns-3-dev-git/blob/ns-3.41/doc/manual/source/events.rst) · [Random Variables](https://github.com/nsnam/ns-3-dev-git/blob/ns-3.41/doc/manual/source/random-variables.rst)
7. J. S. H. van Leeuwaarden (2005), [*Queueing Models for Cable Access Networks*](https://research.tue.nl/p/en/research-outputs/queueing-models-for-cable-access-networks), Technische Universiteit Eindhoven. [Mục 2.1, công thức (2.1), trang in 18, trang PDF 29](https://research.tue.nl/files/2250534/200511528.pdf#page=29) mô tả xích M/D/s theo thời gian phục vụ cố định. Đây là nguồn cho phần mở rộng nhiều worker ở §1.7. Bài giảng Chương 3 cho trường hợp M/D/1 dùng làm phép kiểm tra.
8. NIST, [*Difference of Means Confidence Limits*](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffmean.htm) và [công thức bậc tự do Welch–Satterthwaite](https://itl.nist.gov/div898/handbook/eda/section3/eda353.htm). Phép tính bổ sung ở §3.5 dùng hai mẫu độc lập.
9. Mã nguồn, bảng và hình của đồ án. [README](README.md) · [Kết quả tổng hợp](results/summary.md) · [Manifest](results/raw/run_info.json)
