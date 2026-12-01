# S2 · Findings

## 1. Dự đoán so với số đo (n = 8)

Dự đoán: [predictions.yaml](predictions.yaml) (commit trước matrix). Số đo: [`results/s2/matrix.json`](../../results/s2/matrix.json).

| Ô | Dự đoán | Đo | Đúng / sai |
|---|---:|---:|---|
| W1 threads | 1.0 | 1.00 | đúng |
| W1 processes | 2.3 | 1.79 | sai (đoán cao) |
| W1 async | 1.0 | 0.97 | đúng |
| W2 threads | 4.5 | 5.77 | sai (đoán thấp) |
| W2 processes | 8.0 | 1.68 | sai (đoán cao nhiều) |
| W2 async | 1.0 | 1.03 | đúng |
| W3 threads | 8.0 | 7.79 | đúng |
| W3 processes | 4.0 | 4.27 | gần đúng |
| W3 async | 8.0 | 7.83 | đúng |

Giải thích các ô đoán sai:

- **W2 processes (8.0 → 1.68):** Việc quá nhỏ (~0.13 s/task), phần khởi động tốn nhiều hơn hẳn (1.20 s so với threads 0.35 s).
- **W1 processes (2.3 → 1.79):** Chi phí spawn lớn hơn khi ước lượng ở dự đoán.
- **W2 threads (4.5 → 5.77):** Tính nhẩm sai.

## 2. Amdahl (W1, processes)

Số đo: [`results/s2/scale_w1_processes.json`](../../results/s2/scale_w1_processes.json).

| n | Thời gian | S(n) | S/n |
|---:|---:|---:|---:|
| 1 | 2.94 s | 1.00 | 100% |
| 2 | 1.81 s | 1.63 | 81% |
| 4 | 1.49 s | 1.97 | 49% |
| 8 | 1.58 s | 1.86 | 23% |

`S(n) = 1 / (s + (1−s)/n)` → `s = (1/S − 1/n) / (1 − 1/n)`: 0.23 (n=2), 0.34 (n=4), 0.47 (n=8); fit cả 4 điểm s ≈ 0.42 → tối đa 1/s ≈ 2.4×.

`s` nói gì về phần không song song được:

- s phải cố định, trừ khi sẽ tăng khi thêm process. Ở đây s tăng 0.23 → 0.34 → 0.47, và từ 4 lên 8 process còn chậm đi (1.49 s → 1.58 s).

## 3. Policy A (cpu) và B (queue)

Số đo: [`autoscale_cpu_sim.json`](../../results/s2/autoscale_cpu_sim.json), [`autoscale_queue_sim.json`](../../results/s2/autoscale_queue_sim.json), T_cold = 0.19 s (S1).

| | cpu (A) | queue (B) |
|---|---:|---:|
| p95 chờ | 109 s | 2.0 s |
| Worker-giây | 191 | 300 |
| Vượt SLO 2 s | 93% | 0% |
| Chi phí | 15766 | 300 |
| Số lần scale | 0 | 7 |

So sánh và lý do:

- Việc của worker là chờ, bận 100% cũng chỉ dùng 15% CPU (dưới ngưỡng 60%), nên policy CPU không scale lần nào và p95 chờ 109 s. Policy queue nhìn thẳng vào số việc đang chờ: p95 2 s, 0% vượt SLO; tốn thêm worker-giây (191 → 300), đổi lấy chi phí giảm mạnh (15766 → 300).

## 4. Shard

[`results/s2/shard.json`](../../results/s2/shard.json): 6000 kiện, 0 trùng, 0 mất, imbalance 1.02. Hai lỗi đã sửa:

- `hash()` cho kết quả khác ở mỗi process, sửa bằng `crc32`.
- Chia theo kho thì HCM chiếm gần 1 nửa (9/20), nên chia theo mã kiện.
