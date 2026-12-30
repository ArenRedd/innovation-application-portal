"""Fetch the immutable public model artifacts during the Render build."""
from pathlib import Path
from urllib.request import urlretrieve

REPO = "bsgcasa/ai-text-detector-distilbert"
REVISION = "07a004b"
root = Path(__file__).resolve().parents[1] / "detector_model"
root.mkdir(exist_ok=True)
for filename in ("tokenizer.json", "model_int8.onnx"):
    destination = root / filename
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    urlretrieve(f"https://huggingface.co/{REPO}/resolve/{REVISION}/{filename}", temporary)
    temporary.replace(destination)
