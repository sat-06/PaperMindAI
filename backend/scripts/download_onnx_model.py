"""Reproducible ONNX embedding model acquisition and validation script.

Downloads quantized all-MiniLM-L6-v2 ONNX weights and tokenizer JSON directly
without requiring PyTorch, Transformers, or SentenceTransformers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import httpx
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

BASE_URL = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main"
ARTIFACTS = {
    "model_quantized.onnx": f"{BASE_URL}/onnx/model_quantized.onnx",
    "tokenizer.json": f"{BASE_URL}/tokenizer.json",
    "config.json": f"{BASE_URL}/config.json",
}
EXPECTED_DIM = 384


def download_file(url: str, dest: Path) -> str:
    """Stream-download a file to disk and compute its SHA-256 digest."""
    sha256 = hashlib.sha256()
    tmp_dest = dest.with_suffix(dest.suffix + ".part")
    with httpx.stream("GET", url, follow_redirects=True, timeout=120.0) as resp:
        resp.raise_for_status()
        with open(tmp_dest, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=65536):
                f.write(chunk)
                sha256.update(chunk)
    tmp_dest.replace(dest)
    return sha256.hexdigest()


def validate_model(model_dir: Path) -> None:
    """Verify tokenizer, ONNX session compatibility, 384-d output, and cosine similarity."""
    model_path = model_dir / "model_quantized.onnx"
    tokenizer_path = model_dir / "tokenizer.json"

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=256)
    tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.enable_mem_pattern = False
    opts.enable_cpu_mem_arena = False
    session = ort.InferenceSession(
        str(model_path), sess_options=opts, providers=["CPUExecutionProvider"]
    )

    samples = [
        "Neural machine translation for low-resource Indic languages.",
        "Machine translation models for Indian regional languages.",
        "Quantum chromodynamics lattice gauge simulation.",
    ]
    encodings = tokenizer.encode_batch(samples)
    input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
    attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
    token_type_ids = np.zeros_like(input_ids, dtype=np.int64)

    input_names = {inp.name for inp in session.get_inputs()}
    feeds = {"input_ids": input_ids, "attention_mask": attention_mask}
    if "token_type_ids" in input_names:
        feeds["token_type_ids"] = token_type_ids

    outputs = session.run(None, feeds)[0]
    mask_expanded = attention_mask[:, :, None].astype(np.float32)
    summed = np.sum(outputs * mask_expanded, axis=1)
    counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
    embeddings = summed / counts
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / np.clip(norms, a_min=1e-12, a_max=None)

    assert embeddings.shape == (3, EXPECTED_DIM), (
        f"Expected shape (3, {EXPECTED_DIM}), got {embeddings.shape}"
    )
    sim_related = float(np.dot(embeddings[0], embeddings[1]))
    sim_unrelated = float(np.dot(embeddings[0], embeddings[2]))
    assert sim_related > sim_unrelated + 0.2, (
        f"Retrieval sanity check failed: related={sim_related:.4f}, unrelated={sim_unrelated:.4f}"
    )
    print(
        f"Validation OK: shape={embeddings.shape}, "
        f"sim_related={sim_related:.4f}, sim_unrelated={sim_unrelated:.4f}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Acquire quantized all-MiniLM-L6-v2 ONNX model")
    parser.add_argument(
        "--output-dir",
        default="./models/all-MiniLM-L6-v2-onnx",
        help="Directory to store ONNX model artifacts",
    )
    parser.add_argument("--force", action="store_true", help="Re-download existing artifacts")
    args = parser.parse_args()

    out_dir = Path(args.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, dict[str, object]] = {}
    for filename, url in ARTIFACTS.items():
        dest = out_dir / filename
        if dest.exists() and not args.force:
            print(f"Exists, skipping download: {dest}")
            digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        else:
            print(f"Downloading {filename} from {url}...")
            digest = download_file(url, dest)
        manifest[filename] = {
            "url": url,
            "sha256": digest,
            "size_bytes": dest.stat().st_size,
        }

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    validate_model(out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
