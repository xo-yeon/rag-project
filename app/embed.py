"""torch 없이 ONNX Runtime으로 임베딩한다."""
from functools import lru_cache

import numpy as np
import onnxruntime
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from app import config

BATCH_SIZE = 16


@lru_cache(maxsize=1)
def _load():
    tokenizer = Tokenizer.from_file(hf_hub_download(config.EMBEDDING_MODEL, "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
    session = onnxruntime.InferenceSession(
        hf_hub_download(config.EMBEDDING_MODEL, config.EMBEDDING_FILE),
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, session


def embed(texts: list[str], prefix: str) -> list[list[float]]:
    # e5 모델은 문서에 "passage: ", 질문에 "query: " 접두어가 필요하다.
    tokenizer, session = _load()
    inputs = {i.name for i in session.get_inputs()}
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        encoded = tokenizer.encode_batch([prefix + t for t in texts[start : start + BATCH_SIZE]])
        ids = np.array([e.ids for e in encoded], dtype=np.int64)
        mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in inputs:
            feed["token_type_ids"] = np.zeros_like(ids)
        hidden = session.run(None, feed)[0]
        weights = mask[:, :, None]
        pooled = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
        pooled /= np.linalg.norm(pooled, axis=1, keepdims=True)
        vectors.extend(pooled.tolist())
    return vectors
