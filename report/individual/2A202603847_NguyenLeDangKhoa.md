# Báo cáo cá nhân · Lab 17

> Phần dữ kiện (thông tin, link, số liệu, danh sách việc AI làm) do Claude điền từ repo. Các chỗ `✍️` là phần tôi tự viết.

## 1. Thông tin học viên

- Họ và tên: Nguyễn Lê Đăng Khoa ✍️
- MSSV: 2A202603847 ✍️
- Lớp: L3B (Track 2) ✍️
- Email: 26ai.khoanld@vinuni.edu.vn ✍️
- Link repo bài nộp: https://github.com/S0ra1n0/K5-L3L4-Track2-DAY17-NguyenLeDangKhoa-2A202603847-GPU-Platform ✍️
- Ngày học Day17 theo lịch lớp: 2026-12-01
- Môi trường S1 và laptop S2: cùng một laptop: Windows 11, i7-11800H (8 core / 16 luồng), NVIDIA RTX 3070 Laptop 8 GB (sm_86), driver 610.60, Python 3.12.10, PyTorch 2.14.1+cu130 (venv `.venv`)
- Nguồn S1: số đo GPU của mình (GPU local), không dùng fixture.

## 2. Tóm tắt cách làm

Đi từ profile -> Chọn cách chạy song song ở S2 -> policy scale -> Làm S3 + Scale theo hàng đợi ✍️

Checkpoint: CP1–CP5 đã hoàn thành; `python run.py grade` ước tính 67/67 điểm script. ✍️

## 3. Kết quả và bằng chứng

### S1 — GPU

- [STACK.md](../../submission/s1/STACK.md), [OPTIMISE.md](../../submission/s1/OPTIMISE.md), [SETUP-LOCAL.md](../../submission/s1/SETUP-LOCAL.md) (verification ladder), [s1.json](../../results/s1.json)
- Baseline: `results/s1/bench_baseline.json`, profile `results/s1/profile_baseline_summary.json` (chờ dữ liệu 4.7 ms, move+compute 19.6 ms / step)
- Tag tối ưu: `gpu-prep`, `no-item` (không giúp gì), `infer-b256`, `amp`, `train-b64` → `results/s1/bench_<tag>.json`
- Tag export: `train-b64` → infer 37568 img/s (×15.1), train 2460 img/s (×2.43), p95 5.73 ms, T_cold 0.19 s, agreement 0.997
- Thay đổi không giúp ích: `no-item` (train 1170 → 1171 img/s), giải thích trong OPTIMISE.md

### S2 — Cụm worker

- [Dự đoán ban đầu](../../submission/s2/predictions.yaml) (commit `66de96e S2: predictions`, trước commit matrix `ac59b2b`), [FINDINGS.md](../../submission/s2/FINDINGS.md), [s2.json](../../results/s2.json)
- spawn: `python run.py s2 spawn` chạy được; matrix 12/12 ô (`results/s2/matrix.json`); scaling W1 1/2/4/8 (`scale_w1_processes.json`, Amdahl s ≈ 0.42)
- shard: 6000 kiện, 0 trùng, 0 mất, imbalance 1.02 (`shard.json`)
- policy: cpu p95 chờ 109 s, chi phí 15766; queue p95 chờ 2 s, chi phí 300 (`autoscale_cpu_sim.json`, `autoscale_queue_sim.json`)

### S3 — Thiết kế scale

- Ứng dụng: phân loại ảnh kiện hàng LogiX-VN (dùng lại model S1)
- [design.yaml](../../submission/s3/design.yaml), [DESIGN.md](../../submission/s3/DESIGN.md) (8 câu hỏi theo 8 mục), manifest: [classifier-gpu.yaml](../../submission/s3/manifests/classifier-gpu.yaml), [classifier-autoscale.yaml](../../submission/s3/manifests/classifier-autoscale.yaml), [preprocess.yaml](../../submission/s3/manifests/preprocess.yaml)
- `python run.py s3 check`: 22/22
- Bonus: tự cài driver/CUDA/PyTorch trên GPU local, verification ladder trong [SETUP-LOCAL.md](../../submission/s1/SETUP-LOCAL.md)

## 4. Quyết định kỹ thuật

Tăng batch, vì GPU rảnh nên cho nhiều việc làm hơn, giảm áp lực lên CPU.Scale theo queue thay vì CPU (~100s -> ~2s) ✍️

## 5. Khó khăn và cách xử lý

Khi đo thì GPU bị các app khác chiếm tầm 30-40% nên tắt đi và đo lại. Lệnh profile báo lỗi không ghi được trace vì không tồn tại folder `result/s1`✍️

## 6. Tự đánh giá

- Điểm script ước tính (`python run.py grade`): 67/67. Điểm TA (33) và bonus chưa chấm.

**Công cụ AI đã dùng: Claude Code (Claude Opus 5.5)**

| Việc | AI làm | Tôi làm |
|---|---|---|
| Đọc đề, checklist | Tóm tắt luật/quy trình, tạo checklist cá nhân | Đọc, theo dõi |
| CP1 môi trường | Chọn bản PyTorch `cu130`, đưa lệnh, tạo khung + điền bảng môi trường `SETUP-LOCAL.md` | Tự cài, tự chạy ladder, dán output, viết lý do và nhận xét |
| STACK.md | Viết nháp từ `env.json` và ladder | Duyệt |
| Code S1, S2 | Sửa `pipeline.py`, `executors.py`, `demo_spawn.py`, `shard.py`, viết `policy_queue` | Duyệt |
| Chạy đo | Chạy bench/profile S1, matrix/scale/shard/autoscale S2, export (số do harness đo, không sửa tay) | Chạy profile baseline, tắt app khi đo |
| Dự đoán S2 | Giải thích công thức speed-up, t_spawn | Tự chọn 9 số và viết lý do |
| OPTIMISE.md, FINDINGS.md | Giải thích từng kết quả, chép câu trả lời của tôi vào file, thêm bảng số | Trả lời từng câu bằng lời của mình |
| design.yaml, manifest | Đề xuất giả định tải, tính sizing/chi phí, viết 3 manifest | Chọn ứng dụng, duyệt |
| DESIGN.md | Gợi ý chữ khoá cho 8 mục, ghép thành file + bảng số | Xác nhận chữ khoá |
| Commit | — | Tự commit và push |

## 7. Tài liệu tham khảo

- Repo đề bài: https://github.com/VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform
- Dữ liệu: CIFAR-10 (Krizhevsky 2009) qua torchvision
- PyTorch wheel index: https://download.pytorch.org/whl/cu130
