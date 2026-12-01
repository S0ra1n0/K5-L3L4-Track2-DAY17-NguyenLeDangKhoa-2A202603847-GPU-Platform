# Stack GPU của máy mình · S1

Nguồn số liệu: [`results/env.json`](../../results/env.json) (`python run.py check env`) và verification ladder trong [SETUP-LOCAL.md](SETUP-LOCAL.md).

## 1. Chuỗi từ phần cứng đến framework

Đọc từ dưới lên. Mỗi mũi tên ghi điều kiện để tầng trên dùng được tầng dưới.

```text
┌──────────────────────────────────────────────────────────────────────┐
│ Ứng dụng      lab/s1/pipeline.py (ResNet-18) + torchvision 0.29.1    │
└──────────────────────────────▲───────────────────────────────────────┘
                               │ gọi API torch
┌──────────────────────────────┴───────────────────────────────────────┐
│ Framework     PyTorch 2.14.1+cu130                                   │
│               kernel build sẵn cho: sm_75 sm_80 sm_86 sm_90 sm_100   │
│               sm_120                                                 │
└──────────────────────────────▲───────────────────────────────────────┘
                               │ đóng gói kèm trong wheel
┌──────────────────────────────┴───────────────────────────────────────┐
│ CUDA runtime  cudart 13.0 + cuBLAS + cuDNN 9.24 (92400)              │
│ + thư viện    (không cài CUDA toolkit / nvcc trên máy)               │
└──────────────────────────────▲───────────────────────────────────────┘
                               │ điều kiện: CUDA runtime 13.0 ≤ 13.3
┌──────────────────────────────┴───────────────────────────────────────┐
│ Driver        user-mode (nvcuda.dll): CUDA UMD Version 13.3          │
│               kernel-mode (KMD): 610.60, Windows 11, WDDM            │
└──────────────────────────────▲───────────────────────────────────────┘
                               │ điều kiện: kernel có cho sm_86
┌──────────────────────────────┴───────────────────────────────────────┐
│ Phần cứng     NVIDIA GeForce RTX 3070 Laptop GPU, 8 GB VRAM          │
│               Ampere, compute capability 8.6 (sm_86)                 │
└──────────────────────────────────────────────────────────────────────┘
```

Hai điều kiện để cả chuỗi chạy:

| Điều kiện | Máy mình | Bằng chứng |
|---|---|---|
| CUDA runtime trong wheel ≤ CUDA tối đa driver hỗ trợ | 13.0 ≤ 13.3 ✓ | `nvidia-smi` (Tầng 2), `torch.version.cuda` (Tầng 3) |
| Wheel có kernel cho kiến trúc GPU | `sm_86` có trong `get_arch_list()` ✓ | Tầng 3; Tầng 4 chạy matmul thật trên GPU không lỗi |

Ghi chú: GPU dùng chung với màn hình (`Disp.A: On`, WDDM). Lúc kiểm tra, các app khác đã chiếm khoảng 2.9 GB VRAM và 32% GPU, nên khi đo S1 phải tắt chúng để số đo không bị nhiễu.

## 2. Câu hỏi 1 · Wheel PyTorch build cho CUDA mới hơn mức driver hỗ trợ

- **Lỗi:** `import torch` vẫn thành công, nhưng `torch.cuda.is_available()` trả `False`, kèm cảnh báo dạng *"The NVIDIA driver on your system is too old"*. Nếu cố đưa tensor lên GPU (`.cuda()`) sẽ báo lỗi *"CUDA driver version is insufficient for CUDA runtime version"*.
- **Tầng:** chỗ nối giữa **CUDA runtime** (đóng gói trong wheel) và **driver** (user-mode). Driver chỉ chạy được runtime có phiên bản tối đa bằng số `CUDA UMD Version` mà nó báo. PyTorch và phần cứng không có lỗi.
- **Cách sửa:** nâng driver, hoặc cài wheel có CUDA thấp hơn. Máy mình chọn `cu130` vì 13.0 ≤ 13.3.
- **Lưu ý:** trong cùng một phiên bản CUDA chính (13.x), NVIDIA có cơ chế *minor version compatibility*, nên lệch phiên bản phụ đôi khi vẫn chạy được nhưng thiếu một số tính năng. Lỗi rõ ràng nhất xảy ra khi lệch phiên bản chính, ví dụ wheel CUDA 13 trên driver chỉ hỗ trợ CUDA 12.

## 3. Câu hỏi 2 · Image chỉ build cho `sm_90` chạy trên GPU của mình (`sm_86`)

- `sm_90` là kiến trúc Hopper (H100), mới hơn Ampere `sm_86` của mình. Mã máy (SASS) build cho một kiến trúc không chạy được trên kiến trúc cũ hơn. Mã trung gian PTX cho `compute_90` cũng không biên dịch ngược xuống `sm_86` được.
- **Hiện tượng:** khi import, PyTorch cảnh báo dạng *"NVIDIA GeForce RTX 3070 Laptop GPU with CUDA capability sm_86 is not compatible with the current PyTorch installation"*. `is_available()` vẫn có thể là `True` vì driver và runtime vẫn ổn, nhưng phép tính đầu tiên trên GPU báo lỗi **`CUDA error: no kernel image is available for execution on the device`**.
- **Tầng:** **framework, ở khâu build**: binary không có kernel cho kiến trúc này. Driver, runtime và phần cứng vẫn ổn.
- **Cách sửa:** dùng image hoặc wheel có build cho `sm_86`, hoặc tự build với `TORCH_CUDA_ARCH_LIST="8.6"`. Wheel chính thức mình đang dùng build cho cả `sm_86` lẫn `sm_90` (Tầng 3), nên không gặp lỗi này.
