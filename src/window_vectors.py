"""Local-only frozen sentence features for S009. Cache has no raw text."""
import hashlib
from pathlib import Path
import random

from src.window_pilot import cases, words, prefix, read_split

MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
REV = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
FOLDER = (Path.home() / ".cache/huggingface/hub" /
          ("models--sentence-transformers--" + MODEL) / "snapshots" / REV)


def data():
    rows = list(read_split("D001"))
    if len(rows) != 1300:
        raise ValueError("unexpected size")
    random.Random(42).shuffle(rows)
    tr, dv = rows[:1040], rows[1040:1170]
    a, raw = list(cases(tr)), list(cases(dv))
    seen = {words(r[2]) for r in a}
    b = [r for r in raw if words(r[2]) not in seen]
    if (len(a), len(raw), len(b)) != (11714, 1482, 1445):
        raise ValueError("split mismatch")
    windows = [prefix(tr, r, 8) for r in a]+[prefix(dv, r, 8) for r in b]
    return a, b, windows


def vectors(windows):
    import numpy as np
    texts = sorted({text for h in windows for _, text in h}, key=lambda x: (len(x), x))
    digest = hashlib.sha256((REV+repr(texts)).encode()).hexdigest()
    cache = Path(__file__).resolve().parents[1]/"private"/"S009"/(digest+".npy")
    cache.parent.mkdir(exist_ok=True, parents=True)
    if not cache.exists():
        import torch
        from transformers import BertModel
        from tokenizers import Tokenizer
        model = BertModel.from_pretrained(str(FOLDER), local_files_only=True,
                                          use_safetensors=True).eval()
        tokenizer = Tokenizer.from_file(str(FOLDER/"tokenizer.json"))
        tokenizer.enable_truncation(max_length=128)
        pad = tokenizer.token_to_id("<pad>")
        if pad is None:
            raise ValueError("unknown padding")
        tokenizer.enable_padding(pad_id=pad, pad_token="<pad>")
        batches = []
        with torch.inference_mode():
            for k in range(0, len(texts), 48):
                enc = tokenizer.encode_batch(texts[k:k+48])
                ids = torch.tensor([r.ids for r in enc])
                mask = torch.tensor([r.attention_mask for r in enc])
                last = model(input_ids=ids, attention_mask=mask).last_hidden_state
                pooled = (last*mask.unsqueeze(-1)).sum(1)/mask.sum(1, keepdim=True)
                batches.append(torch.nn.functional.normalize(pooled).numpy())
                if k % 4800 == 0:
                    print("encoded", k+len(enc), "/", len(texts), flush=True)
        tmp = cache.with_suffix(".partial")
        with tmp.open("wb") as f:
            np.save(f, np.vstack(batches))
        tmp.replace(cache)
    values = np.load(cache, allow_pickle=False)
    if values.shape != (len(texts), 384) or not np.isfinite(values).all():
        raise ValueError("invalid features")
    return dict(zip(texts, values))


if __name__ == "__main__":
    vectors(data()[2])
