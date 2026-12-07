import os
os.environ['KERAS_BACKEND'] = 'torch'
import numpy as np
from PIL import Image
import app.services.inference as service
import torch
from torchvision.models import MobileNet_V2_Weights, mobilenet_v2
from pathlib import Path

image = Image.open(r'C:\Users\ADMINI~1\AppData\Local\Temp\codex-clipboard-7577b6dd-0d3a-4358-9436-dc4b4d0b06a2.png').convert('RGB')
model = service._load_identity_model()
fruit_indices = [i for i, name in enumerate(service._identity_labels) if name in service._FRUIT_CLASS_LABELS]
for key, crop in [('whole', image), ('fruit', image.crop((75, 10, 265, 220))), ('body', image.crop((84, 35, 260, 210)))]:
    pixels = np.asarray(crop.resize((180, 180), Image.Resampling.BILINEAR), dtype=np.float32)[None, ...]
    logits = np.asarray(model.predict(pixels, verbose=0))[0][fruit_indices]
    scores = np.exp(logits - logits.max())
    scores /= scores.sum()
    top = np.argsort(scores)[-5:][::-1]
    print(key, [(service._identity_labels[fruit_indices[i]], round(float(scores[i]), 3)) for i in top])

weights_path = Path('../ai_model/models/mobilenet_v2_imagenet1k_v2.pth')
if weights_path.exists():
    weights = MobileNet_V2_Weights.DEFAULT
    imagenet = mobilenet_v2(weights=None)
    imagenet.load_state_dict(torch.load(weights_path, map_location='cpu', weights_only=True))
    imagenet.eval()
    for key, crop in [('fruit', image.crop((75, 10, 265, 220))), ('body', image.crop((84, 35, 260, 210)))]:
        tensor = weights.transforms()(crop).unsqueeze(0)
        with torch.inference_mode():
            scores = imagenet(tensor).softmax(1)[0]
        top = scores.topk(5).indices.tolist()
        print('imagenet', key, [(weights.meta['categories'][i], round(float(scores[i]), 3)) for i in top])
