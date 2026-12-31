import subprocess, urllib.request
import shutil
print("GPUTOOL", shutil.which("nvidia-smi"))
import torch, diffusers, transformers
print("CUDA", torch.cuda.is_available(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
print("VERSIONS torch", torch.__version__, "diffusers", diffusers.__version__, "transformers", transformers.__version__)
try:
    urllib.request.urlopen("https://huggingface.co", timeout=20)
    print("INTERNET yes")
except Exception as exc:
    print("INTERNET no", exc)
