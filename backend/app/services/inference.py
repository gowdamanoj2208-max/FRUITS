"""Inference adapters for the bundled experimental MobileNetV2 freshness model."""
from io import BytesIO
import json
from pathlib import Path
from ..config import settings

_model = None
_labels = None
_kind = None
_attempted = False
_load_error = None
_identity_model = None
_identity_labels = None
_identity_attempted = False
_identity_error = None
_generic_fruit_model = None
_generic_fruit_categories = None
_generic_fruit_attempted = False
_GENERIC_FRUIT_LABELS = {
    948: "Apple", 949: "Strawberry", 950: "Orange", 951: "Lemon",
    952: "Fig", 953: "Pineapple", 954: "Banana", 955: "Jackfruit",
    956: "Custard apple", 957: "Pomegranate",
}
_FRUIT_CLASS_LABELS = {
    "apple", "banana", "grapes", "kiwi", "lemon", "mango",
    "orange", "pear", "pineapple", "pomegranate", "tomato", "watermelon",
}


def _load():
    global _model, _labels, _kind, _attempted, _load_error
    if _attempted:
        return _model
    _attempted = True
    path = Path(settings.model_path)
    if not path.exists():
        _load_error = f"Model file not found: {path}"
        return None
    try:
        if path.suffix.lower() in {".pth", ".pt"}:
            import torch
            from torchvision import models
            model = models.mobilenet_v2(weights=None)
            model.classifier = torch.nn.Sequential(
                torch.nn.Dropout(0.3),
                torch.nn.Linear(model.classifier[1].in_features, 2),
            )
            state = torch.load(path, map_location="cpu", weights_only=True)
            if isinstance(state, dict) and "state_dict" in state:
                state = state["state_dict"]
            if state and all(k.startswith("module.") for k in state):
                state = {k.removeprefix("module."): v for k, v in state.items()}
            model.load_state_dict(state, strict=True)
            model.eval()
            _model, _labels, _kind = model, ["Fresh", "Stale"], "experimental-mobilenetv2-freshness"
        else:
            import tensorflow as tf
            labels_path = path.with_suffix(".labels.json")
            if not labels_path.exists():
                _load_error = f"Matching labels file not found: {labels_path}"
                return None
            _model = tf.keras.models.load_model(path)
            _labels = json.loads(labels_path.read_text(encoding="utf-8"))
            _kind = "configured-keras"
    except Exception as exc:
        _load_error = f"Could not load model: {type(exc).__name__}: {exc}"
        _model = None
    return _model

def model_status():
    if _load() is None:
        return {"status": "unavailable", "detail": _load_error or "Model unavailable"}
    return {"status": _kind, "detail": "Freshness is estimated separately. Fruit names use an experimental produce classifier plus ImageNet fruit labels for apple, banana, custard apple, fig, jackfruit, lemon, orange, pineapple, pomegranate, and strawberry. Other names may be inaccurate."}

def _load_generic_fruit_model():
    global _generic_fruit_model, _generic_fruit_categories, _generic_fruit_attempted
    if _generic_fruit_attempted:
        return _generic_fruit_model
    _generic_fruit_attempted = True
    path = Path(settings.model_path).with_name("mobilenet_v2_imagenet1k_v2.pth")
    if not path.exists():
        return None
    try:
        import torch
        from torchvision.models import MobileNet_V2_Weights, mobilenet_v2
        weights = MobileNet_V2_Weights.DEFAULT
        model = mobilenet_v2(weights=None)
        model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
        model.eval()
        _generic_fruit_model = model
        _generic_fruit_categories = weights.meta["categories"]
    except Exception:
        _generic_fruit_model = None
    return _generic_fruit_model

def _looks_like_green_grape_cluster(image):
    """Catch hanging green grape bunches that the fruit model confuses with kiwi."""
    import numpy as np
    from PIL import Image
    pixels = np.asarray(image.convert("RGB").resize((160, 160)), dtype=np.float32)
    red, green, blue = pixels.transpose(2, 0, 1)
    highest = np.maximum(np.maximum(red, green), blue)
    lowest = np.minimum(np.minimum(red, green), blue)
    green_mask = (green > red * 0.82) & (green > blue * 1.02) & ((highest - lowest) > 24) & (green > 50)
    active_rows = np.flatnonzero(green_mask.sum(axis=1) >= 4)
    if green_mask.mean() < 0.12 or len(active_rows) < 60:
        return False
    widths = green_mask.sum(axis=1)[active_rows]
    taper = np.corrcoef(active_rows, widths)[0, 1]
    return bool(np.isfinite(taper) and taper < -0.55)

def _load_identity_model():
    global _identity_model, _identity_labels, _identity_attempted, _identity_error
    if _identity_attempted:
        return _identity_model
    _identity_attempted = True
    path = Path(settings.model_path).with_name("fruit_produce_classifier.keras")
    labels_path = path.with_name("fruit_produce_labels.json")
    if not path.exists():
        _identity_error = f"Fruit-name model not found: {path}"
        return None
    try:
        import os
        os.environ["KERAS_BACKEND"] = "torch"
        import keras
        model = keras.models.load_model(path, compile=False)
        _identity_model = model
        _identity_labels = json.loads(labels_path.read_text(encoding="utf-8"))
        if len(_identity_labels) != int(model.output_shape[-1]):
            raise ValueError("Fruit-name label count does not match model output")
    except Exception as exc:
        _identity_error = f"Could not load fruit-name model: {type(exc).__name__}: {exc}"
        _identity_model = None
    return _identity_model

def _identify_fruit(raw: bytes):
    if _load_identity_model() is None:
        return "Unrecognized fruit", 0.0
    import numpy as np
    from io import BytesIO
    from PIL import Image
    image = Image.open(BytesIO(raw)).convert("RGB").resize((180, 180), Image.Resampling.BILINEAR)
    pixels = np.asarray(image, dtype=np.float32)[None, ...]
    logits = np.asarray(_identity_model.predict(pixels, verbose=0))[0]
    # This page is for fruit photos: normalize among the classifier's fruit
    # labels so common fruit guesses are not suppressed by vegetable classes.
    fruit_indices = [i for i, label in enumerate(_identity_labels) if label in _FRUIT_CLASS_LABELS]
    fruit_scores = logits[fruit_indices]
    fruit_scores = np.exp(fruit_scores - np.max(fruit_scores))
    fruit_scores = fruit_scores / np.sum(fruit_scores)
    best = int(np.argmax(fruit_scores))
    name = _identity_labels[fruit_indices[best]].title()
    score = float(fruit_scores[best])

    if name == "Kiwi" and "grapes" in _identity_labels:
        grape_index = _identity_labels.index("grapes")
        image = Image.open(BytesIO(raw)).convert("RGB")
        width, height = image.size
        # Try a tighter view as well: page photos often contain white margins,
        # and the bunch shape is easier to see after those margins are removed.
        candidate_views = [image]
        for left, top, right, bottom in ((0.10, 0.05, 0.90, 0.90), (0.15, 0.02, 0.92, 0.68), (0.20, 0.02, 0.90, 0.65)):
            box = (int(width * left), int(height * top), int(width * right), int(height * bottom))
            if box[2] > box[0] and box[3] > box[1]:
                candidate_views.append(image.crop(box))
        for view in candidate_views:
            if not _looks_like_green_grape_cluster(view):
                continue
            view_pixels = np.asarray(view.resize((180, 180)), dtype=np.float32)[None, ...]
            view_logits = np.asarray(_identity_model.predict(view_pixels, verbose=0))[0]
            view_top = int(np.argmax(view_logits[fruit_indices]))
            view_name = _identity_labels[fruit_indices[view_top]].title()
            view_top_indices = np.argsort(view_logits)[-6:]
            # A green, downward-tapering cluster plus Grapes in the model's
            # leading candidates breaks its common Kiwi/Grapes confusion.
            if view_name == "Kiwi" and grape_index in view_top_indices and view_logits[fruit_indices[view_top]] - view_logits[grape_index] < 4.0:
                grape_probability = float(np.exp(view_logits[grape_index] - np.max(view_logits[fruit_indices])))
                return "Grapes", max(grape_probability, 0.35)

    # The 36-class produce model has no strawberry class, so it tends to force
    # strawberry photos into pomegranate/tomato. Use the already-bundled
    # ImageNet MobileNet as a second opinion for its explicit fruit categories.
    generic_model = _load_generic_fruit_model()
    if generic_model is not None:
        import torch
        from torchvision.models import MobileNet_V2_Weights
        generic_weights = MobileNet_V2_Weights.DEFAULT
        image = Image.open(BytesIO(raw)).convert("RGB")
        tensor = generic_weights.transforms()(image).unsqueeze(0)
        with torch.inference_mode():
            generic_scores = torch.softmax(generic_model(tensor), dim=1)[0]
        generic_index = int(torch.argmax(generic_scores).item())
        generic_score = float(generic_scores[generic_index].item())
        if generic_index in _GENERIC_FRUIT_LABELS and generic_score >= 0.20:
            return _GENERIC_FRUIT_LABELS[generic_index], generic_score

    if score < 0.30:
        return "Unrecognized fruit", 0.0
    return name, score

def analyze_image(raw: bytes):
    model = _load()
    if model is None:
        return {"status": "unavailable", "detail": _load_error}
    path = Path(settings.model_path)
    if path.suffix.lower() in {".pth", ".pt"}:
        import numpy as np
        import torch
        from PIL import Image
        image = Image.open(BytesIO(raw)).convert("RGB").resize((224, 224))
        pixels = np.asarray(image, dtype=np.float32) / 255.0
        tensor = torch.from_numpy(pixels).permute(2, 0, 1).unsqueeze(0)
        mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
        tensor = (tensor - mean) / std
        with torch.inference_mode():
            probs = torch.softmax(model(tensor), dim=1)[0]
        idx = int(torch.argmax(probs).item())
        fruit_name, identity_confidence = _identify_fruit(raw)
        return {
            "status": "ok", "fruit_name": fruit_name, "identity_confidence": identity_confidence,
            "quality": _labels[idx],
            "confidence": float(probs[idx].item()), "model_version": _kind,
            "identity_model_version": "fruit-produce-36+imagenet-fruit-labels",
            "defects": [], "model_scope": "Fresh/stale is estimated by the freshness checkpoint. Fruit names use a 36-class produce model and a generic image model that can recognize select additional fruit labels, including strawberry. Results are experimental and not a food safety assessment.",
        }
    import cv2
    import numpy as np
    arr = np.frombuffer(raw, np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid image")
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image = cv2.resize(image, (224, 224))
    x = np.expand_dims(image.astype("float32"), 0)
    probs = model.predict(x, verbose=0)[0]
    idx = int(np.argmax(probs))
    fruit, quality = _labels[idx].split("|", 1)
    return {"status": "ok", "fruit_name": fruit.title(), "quality": quality.title(), "confidence": float(probs[idx]), "model_version": _kind, "defects": []}
