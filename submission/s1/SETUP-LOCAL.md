# Tự cài môi trường GPU local · Verification ladder

> Bằng chứng cho bonus "Tự cài driver, CUDA và PyTorch trên GPU local, có verification ladder" (RUBRIC.md).
> Mỗi tầng: lệnh đã chạy → output thật (dán nguyên văn) → điều kiện đạt → nhận xét của mình.

## 0. Môi trường

| Mục | Giá trị |
|---|---|
| Máy / GPU | Laptop, NVIDIA GeForce RTX 3070 Laptop GPU, 8 GB VRAM, compute capability 8.6 (`sm_86`, Ampere), CPU 16 luồng |
| Hệ điều hành | Windows 11 (AMD64), driver model WDDM |
| Driver NVIDIA | 610.60 |
| CUDA tối đa driver hỗ trợ (`CUDA UMD Version`) | 13.3 |
| CUDA toolkit (`nvcc`) | Không cài (wheel PyTorch đã kèm CUDA runtime) |
| Python | 3.12.10, venv `.venv` |
| PyTorch / torchvision | 2.14.1+cu130 / 0.29.1+cu130 (CUDA runtime 13.0, cuDNN 9.24 = `92400`) |
| Ngày cài | 2026-12-01 |

## 1. Cài đặt

Lệnh đã chạy (theo thứ tự):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r requirements.txt
```

Vì sao chọn bản `cu130`: driver phải hỗ trợ được CUDA mà wheel PyTorch đóng gói, `nvidia-smi` báo `CUDA UMD Version: 13.3`. Tra index của PyTorch thì `cu130` là bản mới nhất mà vẫn nằm trong giới hạn driver. wheel `cu130` có build sẵn cho `sm_86`, Output Tầng 3 chứng minh điều này: `get_arch_list()` có `'sm_86'`.

Lỗi gặp phải khi cài (nếu có) và cách xử lý: Không gặp lỗi, chỉ bị tải chậm do mạng ở trường có nhiều học viên dùng chung, có thấy bị "interrupted" nhưng đã tự động tải tiếp.

## 2. Verification ladder

### Tầng 1 · Phần cứng: hệ điều hành thấy GPU

```powershell
nvidia-smi -L
```

```text
GPU 0: NVIDIA GeForce RTX 3070 Laptop GPU (UUID: GPU-2d722c6a-...)
```

Đạt khi: liệt kê được GPU với UUID.

### Tầng 2 · Driver: driver chạy và báo mức CUDA hỗ trợ

```powershell
nvidia-smi
```

```text
Tue Dec  1 18:43:39 2026       
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 610.60                 KMD Version: 610.60        CUDA UMD Version: 13.3     |
+-----------------------------------------+------------------------+----------------------+
| GPU  Name                  Driver-Model | Bus-Id          Disp.A | Volatile Uncorr. ECC |
| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |
|                                         |                        |               MIG M. |
|=========================================+========================+======================|
|   0  NVIDIA GeForce RTX 3070 ...  WDDM  |   00000000:01:00.0  On |                  N/A |
| N/A   64C    P0             44W /  115W |    2910MiB /   8192MiB |     32%      Default |
|                                         |                        |                  N/A |
+-----------------------------------------+------------------------+----------------------+

+-----------------------------------------------------------------------------------------+
| Processes:                                                                              |
|  GPU   GI   CI              PID   Type   Process name                        GPU Memory |
|        ID   ID                                                               Usage      |
|=========================================================================================|
|    0   N/A  N/A            5896    C+G   ...n\AdobeNotificationClient.exe      N/A      |
|    0   N/A  N/A           10884    C+G   ...cord\app-1.0.9270\Discord.exe      N/A      |
|    0   N/A  N/A           13592    C+G   ...ms\Microsoft VS Code\Code.exe      N/A      |
|    0   N/A  N/A           17476    C+G   ...l\Programs\Opera GX\opera.exe      N/A      |
|    0   N/A  N/A           23344    C+G   ...5n1h2txyewy\TextInputHost.exe      N/A      |
|    0   N/A  N/A           29636    C+G   ...y\StartMenuExperienceHost.exe      N/A      |
|    ...                                                                                  |
+-----------------------------------------------------------------------------------------+
```

Đạt khi: có Driver Version và `CUDA UMD Version` ≥ CUDA của wheel PyTorch.

### Tầng 3 · CUDA runtime + PyTorch: framework thấy GPU

```powershell
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.backends.cudnn.version()); print(torch.cuda.is_available(), torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0)); print(torch.cuda.get_arch_list())"
```

```text
2.14.1+cu130 13.0 92400
True NVIDIA GeForce RTX 3070 Laptop GPU (8, 6)
['sm_75', 'sm_80', 'sm_86', 'sm_90', 'sm_100', 'sm_120']
```

Đạt khi: `True`, đúng tên GPU, và `get_arch_list()` chứa kiến trúc của GPU (capability → `sm_XY`).

### Tầng 4 · Tính toán: kernel chạy thật trên GPU và cho kết quả đúng

```powershell
python -c "import torch; a=torch.randn(2048,2048); g=a.cuda(); print('max diff', (g@g).cpu().sub(a@a).abs().max().item())"
```

```text
max diff 0.00048828125
```

Đạt khi: không lỗi, chênh lệch GPU/CPU nhỏ (sai số làm tròn fp32).

### Tầng 5 · Lab: harness của bài nhận môi trường

```powershell
python run.py check env
```

```text
GPU environment
  os           Windows 11
  python       3.12.10
  torch        2.14.1+cu130
  torch_cuda   13.0
  torch_hip    None
  cudnn        92400
  capability   [8, 6]
  driver       610.60   (NVIDIA GeForce RTX 3070 Laptop GPU, 8192 MiB)
  ✓ GPU visible to PyTorch: NVIDIA GeForce RTX 3070 Laptop GPU
  saved results/env.json — you will explain this stack in submission/s1/STACK.md
```

Đạt khi: `✓ GPU visible to PyTorch`, tạo `results/env.json`.

## 3. Nhận xét

**ladder có thứ tự từ dưới lên:** mỗi tầng chỉ có nghĩa khi tầng dưới nó đã đạt

| Tầng hỏng | Triệu chứng thường thấy | Lỗi nằm ở đâu |
| :---: | :--- | :--- |
| **1** | `nvidia-smi -L` không thấy GPU | Phần cứng, BIOS, chế độ GPU tích hợp |
| **2** | `nvidia-smi` lỗi hoặc không tìm thấy lệnh | Chưa cài driver hoặc driver hỏng |
| **3** | `is_available() = False`, hoặc cảnh báo driver quá cũ | Lệch CUDA giữa wheel và driver, hoặc cài nhầm bản CPU-only |
| **3** | GPU không có trong `get_arch_list()` → lỗi `no kernel image is available` | Wheel không build cho kiến trúc GPU này |
| **4** | Lỗi lúc chạy, hoặc chênh lệch lớn | Kernel hoặc bộ nhớ có vấn đề, dù các tầng trên đều báo "thấy GPU" |
