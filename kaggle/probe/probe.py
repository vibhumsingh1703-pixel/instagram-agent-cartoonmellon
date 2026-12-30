import subprocess, urllib.request
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv"], capture_output=True, text=True).stdout)
import torch, diffusers, transformers
print("VERSIONS torch", torch.__version__, "diffusers", diffusers.__version__, "transformers", transformers.__version__)
try:
    urllib.request.urlopen("https://huggingface.co", timeout=20)
    print("INTERNET yes")
except Exception as exc:
    print("INTERNET no", exc)
