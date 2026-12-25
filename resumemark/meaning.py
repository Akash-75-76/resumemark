"""Compares sentences by meaning with all-MiniLM-L6-v2, a small BERT-style model, on the CPU."""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import numpy as np

MODEL = Path(__file__).resolve().parent.parent / "model"


MAX_TOKENS = 128


@lru_cache(maxsize=1)
def _load():
    import onnxruntime as ort

    words = {w: i for i, w in enumerate((MODEL / "vocab.txt").read_text(encoding="utf-8").splitlines())}
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    run = ort.InferenceSession(str(MODEL / "minilm.onnx"), opt, providers=["CPUExecutionProvider"])
    return words, run, {i.name for i in run.get_inputs()}


def tokens(text: str, words: dict[str, int]) -> list[int]:
    """BERT's own way of cutting text: lower case, split at punctuation, then the longest known pieces."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    ids = [words["[CLS]"]]
    for word in re.findall(r"\w+|[^\w\s]", plain.replace("_", " _ ")):
        pieces, start = [], 0
        while start < len(word):
            end = len(word)
            while end > start and ("##" if start else "") + word[start:end] not in words:
                end -= 1
            if end == start:
                pieces = [words["[UNK]"]]
                break
            pieces.append(words[("##" if start else "") + word[start:end]])
            start = end
        ids += pieces
        if len(ids) >= MAX_TOKENS:
            break
    return ids[: MAX_TOKENS - 1] + [words["[SEP]"]]


def vectors(texts: list[str]) -> np.ndarray:
    """One row of 384 numbers per text. Similar meaning gives rows that point the same way."""
    if not texts:
        return np.zeros((0, 384), np.float32)
    words, run, wants = _load()
    rows = []
    for i in range(0, len(texts), 32):
        cut = [tokens(t, words) for t in texts[i : i + 32]]
        size = max(map(len, cut))
        ids = np.array([c + [0] * (size - len(c)) for c in cut], np.int64)
        feed = {"input_ids": ids, "attention_mask": (ids > 0).astype(np.int64), "token_type_ids": np.zeros_like(ids)}
        out = run.run(None, {k: v for k, v in feed.items() if k in wants})[0]
        if out.ndim == 3:  # average the words, ignoring padding
            m = feed["attention_mask"][..., None].astype(np.float32)
            out = (out * m).sum(1) / m.sum(1)
        rows.append(out / np.linalg.norm(out, axis=1, keepdims=True))
    return np.concatenate(rows).astype(np.float32)
