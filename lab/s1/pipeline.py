"""Section 1 · the pipeline you optimise.

This file trains ResNet-18 for one epoch on 10k parcel-sized images and then
serves batched predictions. It is correct, and it is slow ON PURPOSE in
several places. Do not guess which: profile first (`python run.py s1 profile`),
name the bottleneck, change ONE thing, re-measure (`python run.py s1 bench --tag ...`).

Contract with the frozen benchmark (lab/s1/bench.py) — keep these names:
    build_model() -> nn.Module
    make_optimizer(model) -> torch.optim.Optimizer
    train_loader() / infer_loader() -> iterable of (x, y)   x: uint8 or float, any layout
    train_one_epoch(model, opt, loader, device) -> list[float]  (per-step losses)
    prepare_for_inference(model, device) -> nn.Module
    infer_step(model, x_on_device) -> logits   (x already moved by the bench)
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F
import torchvision
import torchvision.transforms as T
from PIL import Image

from lab.common import DATA

IMAGE_SIZE = 64          # the camera crop size used at the sorting station
BATCH_SIZE = 64
INFER_BATCH = 256
NUM_WORKERS = 0
MEAN, STD = (0.491, 0.482, 0.447), (0.247, 0.243, 0.262)


class ParcelImages(torch.utils.data.Dataset):
    """Raw uint8 32x32 HWC images; resize + normalise now happen on the GPU (gpu_preprocess)."""
    def __init__(self, split: str):
        d = np.load(DATA / "cifar10k.npz")
        self.x = torch.from_numpy(d[f"x_{split}"]).permute(0, 3, 1, 2).contiguous()  # uint8 NCHW
        self.y = torch.from_numpy(d[f"y_{split}"].astype(np.int64))

    def __len__(self):
        return len(self.y)

    def __getitem__(self, i):
        return self.x[i], self.y[i]


class BatchLoader:
    """Slices whole batches out of the in-memory uint8 tensor (no per-image Python work)."""
    def __init__(self, ds: ParcelImages, batch_size: int, shuffle: bool):
        self.dataset, self.batch_size, self.shuffle = ds, batch_size, shuffle

    def __len__(self):
        return (len(self.dataset) + self.batch_size - 1) // self.batch_size

    def __iter__(self):
        n = len(self.dataset)
        idx = torch.randperm(n) if self.shuffle else torch.arange(n)
        for i in range(0, n, self.batch_size):
            j = idx[i:i + self.batch_size]
            yield self.dataset.x[j], self.dataset.y[j]


_MEAN_STD = {}


def gpu_preprocess(x):
    """uint8 NCHW 32x32 on device -> normalised float 64x64 (same maths as PIL bilinear + ToTensor + Normalize)."""
    key = x.device
    if key not in _MEAN_STD:
        _MEAN_STD[key] = (torch.tensor(MEAN, device=x.device).view(1, 3, 1, 1),
                          torch.tensor(STD, device=x.device).view(1, 3, 1, 1))
    mean, std = _MEAN_STD[key]
    x = x.float().div_(255)
    x = F.interpolate(x, size=(IMAGE_SIZE, IMAGE_SIZE), mode="bilinear", align_corners=False)
    return (x - mean) / std


def build_model() -> torch.nn.Module:
    return torchvision.models.resnet18(num_classes=10)


def make_optimizer(model):
    return torch.optim.SGD(model.parameters(), lr=0.05, momentum=0.9, weight_decay=5e-4)


def train_loader():
    return BatchLoader(ParcelImages("train"), BATCH_SIZE, shuffle=True)


def infer_loader():
    return BatchLoader(ParcelImages("test"), INFER_BATCH, shuffle=False)


def train_one_epoch(model, opt, loader, device) -> list[float]:
    model.train()
    model.to(memory_format=torch.channels_last)
    scaler = torch.amp.GradScaler("cuda")
    losses = []
    for step, (x, y) in enumerate(loader):
        x, y = x.to(device), y.to(device)
        with torch.autocast("cuda", dtype=torch.float16):   # fp16 tensor cores on sm_86
            loss = F.cross_entropy(model(gpu_preprocess(x).contiguous(memory_format=torch.channels_last)), y)
        opt.zero_grad()
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        losses.append(loss.detach())          # stays on GPU: no CPU<->GPU sync per step
    return torch.stack(losses).float().cpu().tolist()   # one sync at the end of the epoch


def prepare_for_inference(model, device):
    return model.to(device).eval().half().to(memory_format=torch.channels_last)


@torch.no_grad()
def infer_step(model, x):
    return model(gpu_preprocess(x).half().contiguous(memory_format=torch.channels_last))
