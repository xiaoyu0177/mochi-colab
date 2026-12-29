"""One remote arithmetic check. No user files, downloads or installs."""
import torch

if not torch.cuda.is_available():
    raise RuntimeError("CUDA unavailable")
value = torch.tensor([2, 3, 4], device="cuda").square().sum().item()
if value != 29:
    raise RuntimeError("Unexpected CUDA result")
print("MOCHI_CUDA_OK", torch.cuda.get_device_name(0), value)
