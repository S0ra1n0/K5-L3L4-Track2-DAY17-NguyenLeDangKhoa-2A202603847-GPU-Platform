# Tối ưu pipeline S1

> Mỗi tag: **nút thắt mình thấy → mình đổi gì → số trước/sau → vì sao**.
> Mỗi lượt chỉ đổi một thứ, cộng dồn lên lượt trước. Số liệu lấy từ `results/s1/bench_<tag>.json`, `results/s1/profile_baseline_summary.json` và `python run.py s1 report`.

## Môi trường đo

- GPU / driver / torch: xem [STACK.md](STACK.md)
- Điều kiện đo: cắm sạc, đã tắt app dùng GPU, `nvidia-smi` báo GPU-Util ~2 % (P8) trước khi chạy.

## Bảng tổng hợp

| Tag | Thay đổi | Train img/s | Infer img/s | p95 (ms) | Cold (s) | Agreement | Loss tail | Hợp lệ | Commit |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| baseline | — | 1012 | 2486 | 3.90 | 0.1 | 1.000 | 1.845 | ✓ | `e285377` |
| gpu-prep | resize + normalize trên GPU | 1170 | 4575 | 4.04 | 0.1 | 0.995 | 1.914 | ✓ | `170d1be` |
| no-item | bỏ `loss.item()` mỗi step | 1171 | 4559 | 4.04 | 0.2 | 0.998 | 1.876 | ✓ | `72043d1` |
| infer-b256 | `INFER_BATCH` 16 → 256 | 1167 | 20205 | 11.67 | 0.2 | 0.996 | 1.844 | ✓ | `81ab5c0` |
| amp | fp16 autocast + GradScaler, infer `.half()` + channels_last | 1057 | 35299 | 7.92 | 0.2 | 0.997 | 1.833 | ✓ | `05aa8eb` |
| train-b64 | `BATCH_SIZE` 16 → 64 | 2460 | 37568 | 5.73 | 0.2 | 0.997 | 1.655 | ✓ | `a243aeb` |

Tag được export (`s1 export`): **train-b64** → `results/s1.json` (X = 37568 img/s, batch 256, p95 5.73 ms, T_cold = 0.19 s). So với baseline: train ×2.43, infer ×15.11.

## baseline

**Profile** (`results/s1/profile_baseline_summary.json` và bảng profiler):

| Chỉ số | Giá trị |
|---|---:|
| Chờ dữ liệu / step (median) | 4.7 ms |
| Move + compute / step (median) | 19.6 ms |
| GPU thực sự bận (Self CUDA 219.6 ms / 35 step) | ~6.3 ms |

**Nút thắt mình thấy:** Chậm ở move+compute, GPU lại rảnh ở phần lớn thời gian đó.

## Tag: `gpu-prep`

- **Nút thắt mình thấy (trước khi sửa):** CPU chuẩn hóa từng ảnh một (16 lần/batch).
- **Mình đổi gì:** giữ ảnh uint8 32×32 trong RAM, cắt cả batch, resize 32→64 + normalize trên GPU (`gpu_preprocess` trong `pipeline.py`).
- **Số trước → sau:** train 1012 → 1170 img/s, infer 2486 → 4575 img/s (×1.84), agreement 0.995.
- **Vì sao:** GPU làm cả batch trong 1 lần.

## Tag: `infer-b256`

- **Nút thắt mình thấy (trước khi sửa):** inference batch 16, mỗi batch phải ra lệnh riêng.
- **Mình đổi gì:** `INFER_BATCH` 16 → 256.
- **Số trước → sau:** infer 4559 → 20205 img/s (×4.4), p95 4.04 → 11.67 ms.
- **Vì sao:** Tăng batch thì số lần ra lệnh giảm, nhưng xử lý nhiều ảnh hơn trong 1 lần và phải chờ cả batch (nên p95 tăng).

## Tag: `amp`

- **Nút thắt mình thấy (trước khi sửa):** tính toán fp32, chưa dùng tensor core fp16 của GPU.
- **Mình đổi gì:** train dùng `torch.autocast` fp16 + `GradScaler`; infer dùng `model.half()` + `channels_last`.
- **Số trước → sau:** infer 20205 → 35299 img/s, p95 11.67 → 7.92 ms; train 1167 → 1057 img/s (chậm đi).
- **Vì sao:** Infer thì GPU có nhiều việc nên nhanh, train thì bắt CPU làm thêm việc nên chậm.

## Tag: `train-b64`

- **Nút thắt mình thấy (trước khi sửa):** train batch 16, 625 step, CPU ra lệnh không kịp.
- **Mình đổi gì:** `BATCH_SIZE` 16 → 64 (giữ nguyên lr).
- **Số trước → sau:** train 1057 → 2460 img/s, loss tail 1.833 → 1.655.
- **Vì sao:** Số lần ra lệnh giảm 4 lần nên nhanh gấp đôi, loss còn tốt hơn (1.84 → 1.65).

## Thay đổi không giúp gì: `no-item`

- **Mình kỳ vọng:** bỏ `loss.item()` (625 lần CPU chờ GPU mỗi epoch) sẽ làm train nhanh hơn.
- **Mình đổi gì:** giữ loss trên GPU, chỉ chuyển về CPU một lần cuối epoch.
- **Số trước → sau:** train 1170 → 1171 img/s, infer 4575 → 4559 img/s (không đổi).
- **Vì sao không giúp:** Nó cho CPU dừng lại và chờ GPU, trong khi GPU đã xong rồi.

## Đánh đổi throughput / p95 / cold start

| Tag | Infer img/s | p95 (ms) | Batch |
|---|---:|---:|---:|
| no-item | 4559 | 4.04 | 16 |
| infer-b256 | 20205 | 11.67 | 256 |
| train-b64 | 37568 | 5.73 | 256 |

- Tăng batch thì số lần ra lệnh giảm nhưng phải chờ cả batch, nên p95 tăng (4.04 → 11.67 ms).
- Cold start đo được: 0.1–0.2 s (cột `cold`), dùng làm `T_cold` cho S2/S3.

## Kết luận

Nếu chỉ sửa một thứ: **tăng batch**, vì tăng việc cho GPU và giảm việc cho CPU.
