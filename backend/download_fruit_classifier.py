"""Download the MIT-licensed FRUITIQ fruit and produce name classifier."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import time
import urllib.request

URL = "https://huggingface.co/Raemih/fruit-veg-img-classifier/resolve/main/Image_classify.keras"
SIZE = 47_979_655
COUNT = 8
CHUNK = (SIZE + COUNT - 1) // COUNT
PARTS = Path(__file__).resolve().parents[1] / "ai_model" / "models" / "fruit-classifier-parts"
PARTS.mkdir(parents=True, exist_ok=True)

def fetch(index):
    start = index * CHUNK
    end = min(SIZE - 1, start + CHUNK - 1)
    target = PARTS / f"{index:02}.part"
    if target.exists() and target.stat().st_size == end - start + 1:
        return
    for attempt in range(5):
        try:
            request = urllib.request.Request(URL, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(request, timeout=180) as response:
                data = response.read()
            if len(data) != end - start + 1:
                raise RuntimeError(f"Wrong chunk length for part {index}: {len(data)}")
            target.write_bytes(data)
            return
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)

with ThreadPoolExecutor(max_workers=COUNT) as pool:
    futures = [pool.submit(fetch, i) for i in range(COUNT)]
    for finished, task in enumerate(as_completed(futures), 1):
        task.result()
        print(f"Fruit classifier download: {finished}/{COUNT} parts", flush=True)

output = PARTS.parent / "fruit_produce_classifier.keras"
with output.open("wb") as destination:
    for i in range(COUNT):
        with (PARTS / f"{i:02}.part").open("rb") as part:
            destination.write(part.read())
if output.stat().st_size != SIZE:
    raise RuntimeError(f"Classifier file size mismatch: {output.stat().st_size}")
print(f"Classifier downloaded: {output} ({SIZE} bytes)", flush=True)
