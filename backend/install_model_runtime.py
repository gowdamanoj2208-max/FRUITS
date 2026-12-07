"""Fetch and install the pinned CPU PyTorch wheels in parallel range chunks."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import os
import subprocess
import sys
import time
import urllib.request

URL = "https://download.pytorch.org/whl/cpu/torch-2.15.0%2Bcpu-cp314-cp314-win_amd64.whl"
SIZE = 128_631_133
COUNT = 12
CHUNK = (SIZE + COUNT - 1) // COUNT
TMP = Path(os.environ["TEMP"]) / "fruitiq-torch-parts"
TMP.mkdir(exist_ok=True)

def fetch(index: int) -> None:
    start = index * CHUNK
    end = min(SIZE - 1, start + CHUNK - 1)
    part = TMP / f"{index:02}.part"
    if part.exists() and part.stat().st_size == end - start + 1:
        return
    for attempt in range(5):
        try:
            request = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(request, timeout=180) as response:
                data = response.read()
            if len(data) != end - start + 1:
                raise RuntimeError(f"Wrong range length for chunk {index}: {len(data)}")
            part.write_bytes(data)
            return
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)

with ThreadPoolExecutor(max_workers=COUNT) as pool:
    futures = [pool.submit(fetch, i) for i in range(COUNT)]
    for done, future in enumerate(as_completed(futures), 1):
        future.result()
        print(f"Downloaded runtime chunks: {done}/{COUNT}", flush=True)

wheel = Path(os.environ["TEMP"]) / "torch-2.15.0+cpu-cp314-cp314-win_amd64.whl"
with wheel.open("wb") as output:
    for i in range(COUNT):
        with (TMP / f"{i:02}.part").open("rb") as source:
            output.write(source.read())
if wheel.stat().st_size != SIZE:
    raise RuntimeError(f"Wheel size mismatch: {wheel.stat().st_size}")
print("Installing CPU PyTorch runtime…", flush=True)
subprocess.run([sys.executable, "-m", "pip", "install", str(wheel), "torchvision==0.29.2+cpu", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
