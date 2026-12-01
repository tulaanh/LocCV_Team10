"""Local multilingual E5 embeddings and their pinned model assets."""
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import httpx

MODEL_REVISION = "761b726dd34fb83930e26aab4e9ac3899aa1fa78"
MODEL_VERSION = f"multilingual-e5-small:{MODEL_REVISION}:v1"
DIMENSIONS = 384
MODEL_FILES = {
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    "onnx/model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
}


def download_model(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    base_url = f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{MODEL_REVISION}"
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        for source, expected in MODEL_FILES.items():
            target = directory / Path(source).name
            if target.is_file():
                with target.open("rb") as existing:
                    if hashlib.file_digest(existing, "sha256").hexdigest() == expected:
                        continue
            with NamedTemporaryFile(dir=directory, delete=False) as output:
                temporary = Path(output.name)
            try:
                digest = hashlib.sha256()
                with client.stream("GET", f"{base_url}/{source}") as response, temporary.open("wb") as output:
                    response.raise_for_status()
                    for chunk in response.iter_bytes():
                        digest.update(chunk)
                        output.write(chunk)
                if digest.hexdigest() != expected:
                    raise ValueError(f"Sai mã kiểm tra tệp mô hình: {source}")
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)


class CriterionEmbedder:
    def __init__(self, directory: Path):
        self._directory = directory
        self._lock = Lock()
        self._model = None

    def _load(self):
        from onnxruntime import InferenceSession, SessionOptions
        from tokenizers import Tokenizer

        tokenizer = Tokenizer.from_file(str(self._directory / "tokenizer.json"))
        tokenizer.enable_truncation(max_length=512)
        tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
        options = SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        session = InferenceSession(str(self._directory / "model_quantized.onnx"), options,
                                   providers=["CPUExecutionProvider"])
        return tokenizer, session

    def embed(self, texts: list[str], *, query: bool):
        import numpy as np

        prefix = "query: " if query else "passage: "
        with self._lock:
            if self._model is None:
                self._model = self._load()
            tokenizer, session = self._model
            batch = tokenizer.encode_batch([prefix + item for item in texts])
            tensors = {
                "input_ids": np.array([item.ids for item in batch], dtype=np.int64),
                "attention_mask": np.array([item.attention_mask for item in batch], dtype=np.int64),
                "token_type_ids": np.array([item.type_ids for item in batch], dtype=np.int64),
            }
            inputs = {item.name: tensors[item.name] for item in session.get_inputs()}
            hidden, = session.run(["last_hidden_state"], inputs)
        mask = tensors["attention_mask"][..., None]
        pooled = (hidden * mask.astype(np.float32)).sum(axis=1) / mask.sum(axis=1, dtype=np.float32)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        if pooled.shape != (len(texts), DIMENSIONS) or not np.isfinite(norms).all() or (norms == 0).any():
            raise ValueError("Mô hình trả embedding không hợp lệ.")
        return pooled / norms
