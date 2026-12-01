# Phân loại ảnh kiện hàng LogiX-VN · thiết kế cho 100× tải

Số liệu máy kiểm: [design.yaml](design.yaml) · manifest: [classifier-gpu](manifests/classifier-gpu.yaml), [classifier-autoscale](manifests/classifier-autoscale.yaml), [preprocess](manifests/preprocess.yaml)

## 1. Ứng dụng và tải

- 500 dây chuyền, mỗi dây chuyền 6 kiện/s, 1 ảnh/kiện → **3000 ảnh/s** lúc cao điểm (peak/avg = 3).
- Cửa gạt cách camera 0.5 s → **SLO p95 = 200 ms**.
- Đây là giả định (100× so với trạm thử nghiệm hiện tại).

## 2. Nút thắt nằm ở đâu, và bạn biết bằng cách nào

| Tầng | Loại | Bằng chứng |
|---|---|---|
| classifier | GPU | S1: X = 37568 ảnh/s (batch 256), 4575 ảnh/s (batch 16) |
| preprocess (resize) | CPU | S2: thread nhanh ×5.77 với thư viện C (W2) |
| result-writer | IO | S2: async ×7.83 (W3) |

- GPU phân loại, CPU resize, S2 thread nhanh 5.77.

## 3. Sizing

| Tầng | λ·share | X / replica | ρ | replicas peak | W | L = λW | cold start |
|---|---:|---:|---:|---:|---:|---:|---:|
| preprocess | 3000 | 750 | 0.6 | 7 | 10 ms | 30 | 5 s |
| classifier-gpu | 3000 | 4000 | 0.5 | 2 | 40 ms | 120 | 45 s |
| result-writer | 3000 | 2000 | 0.6 | 3 | 20 ms | 60 | 3 s |

`replicas = ⌈λ·share / (X·ρ)⌉`, ví dụ GPU: ⌈3000 / (4000 × 0.5)⌉ = 2.

- Batch 256 chờ lâu: gom đủ 256 ảnh ở 3000 ảnh/s mất ~85 ms → dùng batch ≤ 32, chờ ≤ 20 ms.
- Pod 45 s nên scale sớm: headroom λ·T_cold = 3000 × 45 s = 135,000 ảnh (riêng load model chỉ T_cold = 0.19 s từ S1 → 570 ảnh).

## 4. Kiến trúc

```text
camera ─▶ preprocess (CPU, 4 vCPU) ─▶ queue ─▶ classifier-gpu (T4, batch ≤ 32) ─▶ result-writer (async) ─▶ cửa gạt / DB
```

| Tầng | Loại | Scale theo |
|---|---|---|
| preprocess | Deployment + HPA | concurrency |
| classifier-gpu | Deployment + KEDA | queue depth + lịch đầu ca |
| result-writer | Deployment | queue depth |

- Scale theo hàng đợi, CPU không phản ánh (S2: policy CPU p95 chờ 109 s, policy queue 2 s).

## 5. GPU: loại nào, bao nhiêu, chia sẻ thế nào

- **NVIDIA T4**, 1–2 GPU (min 1, peak 2), **dùng riêng** (dedicated), 1 GPU / pod.
- T4 rẻ ($0.35/giờ), có fp16 (S1: amp tăng infer 20205 → 35299 ảnh/s).

## 6. Manifest

- [classifier-gpu.yaml](manifests/classifier-gpu.yaml): Deployment 2 replica, `nvidia.com/gpu: 1`, Service, PDB `minAvailable: 1`.
- [classifier-autoscale.yaml](manifests/classifier-autoscale.yaml): KEDA theo queue depth (ngưỡng 120 = L) + cron trước mỗi ca.
- [preprocess.yaml](manifests/preprocess.yaml): Deployment CPU + HPA.
- Readiness = model load xong (`/ready` chỉ trả 200 sau khi load weights và chạy 1 batch warm-up).

## 7. Khi nó hỏng

| Tình huống | Phát hiện | Phản ứng |
|---|---|---|
| Đổi đèn / camera | Xem độ tự tin (tỉ lệ dự đoán có max softmax < 0.6 theo từng dây chuyền) | Chuyển kiện sang làn thủ công |
| Đầu ca tải tăng ×3 nhanh hơn 45 s pod Ready | Queue depth, p95 > 150 ms | Scale theo queue, scale trước theo lịch |
| Pod Running chưa Ready / mất node GPU | readinessProbe fail, số replica sẵn sàng < 2 | PDB, 2 node, kiện vào làn quay vòng |
| Kết quả đến sau khi kiện qua cửa gạt | Đếm quyết định trễ theo dây chuyền | Cửa gạt mặc định làn quay vòng |

Chi tiết detect/respond: `failure_modes` trong [design.yaml](design.yaml).

## 8. Chi phí và một phương án rẻ hơn

| | Giá trị |
|---|---:|
| GPU-giờ / ngày tối thiểu | 24 |
| GPU-giờ / ngày peak | 48 |
| Ngày điển hình | 32 GPU-h ($11.2) + 584 vCPU-h ($23.4) = **$34.6** |
| $ / 1,000 ảnh | 0.0004 |

- 34.6$/ngày.
- Phương án rẻ hơn: resize ở camera rẻ hơn (gửi ảnh 64×64 uint8, bỏ tầng preprocess).
