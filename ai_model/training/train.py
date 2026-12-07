"""Transfer learning trainer. Dataset layout: datasets/train/<fruit>_<quality>/*.jpg and datasets/validation/<fruit>_<quality>/*.jpg."""
import argparse,json
from pathlib import Path
import tensorflow as tf

SIZE=(224,224); BATCH=24; FRUITS=["apple","banana","orange","mango","strawberry","grapes","guava","papaya","pineapple","watermelon"]

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",default="../datasets");p.add_argument("--out",default="../models/fruit_quality.keras");a=p.parse_args()
    root=Path(a.data)
    train=tf.keras.utils.image_dataset_from_directory(root/"train",image_size=SIZE,batch_size=BATCH,label_mode="categorical")
    val=tf.keras.utils.image_dataset_from_directory(root/"validation",image_size=SIZE,batch_size=BATCH,label_mode="categorical")
    names=train.class_names
    if any("_" not in n for n in names): raise ValueError("Directory labels must be e.g. apple_fresh, mango_rotten")
    if not {n.split("_",1)[0] for n in names}.issubset(set(FRUITS)): raise ValueError("Dataset has an unsupported fruit label")
    aug=tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal"),tf.keras.layers.RandomRotation(.08),tf.keras.layers.RandomZoom(.1)])
    base=tf.keras.applications.MobileNetV2(include_top=False,weights="imagenet",input_shape=(*SIZE,3));base.trainable=False
    inputs=tf.keras.Input((*SIZE,3));x=aug(inputs);x=tf.keras.applications.mobilenet_v2.preprocess_input(x);x=base(x,training=False);x=tf.keras.layers.GlobalAveragePooling2D()(x);x=tf.keras.layers.Dropout(.25)(x);out=tf.keras.layers.Dense(len(names),activation="softmax")(x);model=tf.keras.Model(inputs,out)
    model.compile(optimizer="adam",loss="categorical_crossentropy",metrics=["accuracy"])
    model.fit(train,validation_data=val,epochs=12,callbacks=[tf.keras.callbacks.EarlyStopping(patience=3,restore_best_weights=True)])
    dest=Path(a.out);dest.parent.mkdir(parents=True,exist_ok=True);model.save(dest)
    dest.with_suffix(".labels.json").write_text(json.dumps([n.replace("_","|",1) for n in names]),encoding="utf-8")
    loss,acc=model.evaluate(val,verbose=0);print(f"Saved {dest}; validation accuracy={acc:.3f}; validation loss={loss:.3f}")
if __name__=="__main__":main()
