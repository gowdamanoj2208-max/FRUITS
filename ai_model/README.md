# FruitIQ image models

The scanner runs two separate classifiers:

1. `models/fruit_produce_classifier.keras` guesses one of 36 fruit/produce labels, using class order from `models/fruit_produce_labels.json`. Its fruit labels include apple, banana, grapes, kiwi, lemon, mango, orange, pear, pineapple, pomegranate, tomato and watermelon. The other labels are vegetables. This is a best-effort visual guess; it can be wrong, and fruits outside its labels cannot be named reliably.
2. `models/fruit_freshness_mobilenetv2.pth` predicts Fresh or Stale. It was trained for apple, banana, bitter gourd, capsicum, orange and tomato. It does not identify the fruit and is not a food-safety assessment.

The 36-class name model is from [Raemih/fruit-veg-img-classifier](https://huggingface.co/Raemih/fruit-veg-img-classifier), licensed MIT. Its model card reports about 3,825 training images and top-3 accuracy of 0.9666; FRUITIQ has not independently validated that score. The freshness model source is [Piyu12/fruit-veg-freshness-mobilenetv2](https://huggingface.co/Piyu12/fruit-veg-freshness-mobilenetv2), licensed Apache-2.0. Validate both with representative local images before relying on their predictions.

Install model runtimes from `backend` with `python -m pip install -r requirements-model.txt`. The fruit-name model uses Keras 3 with its PyTorch backend. `MODEL_PATH` selects the freshness model; the name model and labels are loaded from the same directory. The original custom Keras freshness-model path is also supported with an adjacent `.labels.json` file.
