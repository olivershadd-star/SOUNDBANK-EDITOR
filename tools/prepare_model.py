"""Build step: download CLAP (LAION, Apache-2.0) and pre-compute the category descriptions.

Creates models/clap_audio.onnx and models/labels.npz. Run once before PyInstaller.
"""
import os
import shutil
import sys

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from anks_sorter.classifier import PROMPTS  # noqa: E402

REPO = "Xenova/clap-htsat-unfused"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")


def main():
    os.makedirs(OUT, exist_ok=True)
    audio = hf_hub_download(REPO, "onnx/audio_model.onnx")
    text = hf_hub_download(REPO, "onnx/text_model.onnx")
    tok_path = hf_hub_download(REPO, "tokenizer.json")
    shutil.copy(audio, os.path.join(OUT, "clap_audio.onnx"))

    tok = Tokenizer.from_file(tok_path)
    tok.enable_padding(pad_id=1, pad_token="<pad>")
    tok.enable_truncation(max_length=77)
    sess = ort.InferenceSession(text, providers=["CPUExecutionProvider"])
    in_names = [i.name for i in sess.get_inputs()]
    outs = [o.name for o in sess.get_outputs()]
    out_name = "text_embeds" if "text_embeds" in outs else outs[0]
    print("text model inputs:", in_names, "outputs:", outs)

    names, embs = [], []
    for cat, prompts in PROMPTS.items():
        enc = tok.encode_batch(prompts)
        feed = {}
        if "input_ids" in in_names:
            feed["input_ids"] = np.array([e.ids for e in enc], dtype=np.int64)
        if "attention_mask" in in_names:
            feed["attention_mask"] = np.array([e.attention_mask for e in enc], dtype=np.int64)
        e = sess.run([out_name], feed)[0]
        e = e / np.linalg.norm(e, axis=1, keepdims=True)
        m = e.mean(axis=0)
        embs.append(m / np.linalg.norm(m))
        names.append(cat)
        print("ok", cat)
    np.savez(os.path.join(OUT, "labels.npz"), names=np.array(names), emb=np.stack(embs).astype(np.float32))
    print("models ready in", OUT)


if __name__ == "__main__":
    main()
