set -u
pip install -q -U kaggle
kaggle --version
user="${KAGGLE_USERNAME:-$(kaggle config view 2>/dev/null | sed -n 's/.*username: *//p')}"
echo "RESULT user ${user:-unknown}"
kaggle quota || true
cat > kaggle/probe/kernel-metadata.json <<META
{"id": "$user/reel-probe", "title": "reel-probe", "code_file": "probe.py", "language": "python",
 "kernel_type": "script", "is_private": true, "enable_gpu": true, "enable_internet": true,
 "dataset_sources": [], "competition_sources": [], "kernel_sources": []}
META
kaggle kernels push -p kaggle/probe --accelerator NvidiaTeslaT4 -t 600
for i in $(seq 1 40); do
  s=$(kaggle kernels status "$user/reel-probe" 2>&1); echo "STATUS $s"
  case "$s" in *[Cc]omplete*|*COMPLETE*|*[Ee]rror*|*ERROR*|*CANCEL*) break;; esac
  sleep 20
done
mkdir -p /tmp/probe && kaggle kernels output "$user/reel-probe" -p /tmp/probe
for f in /tmp/probe/*.log; do echo "LOG $f"; cat "$f"; echo; done
