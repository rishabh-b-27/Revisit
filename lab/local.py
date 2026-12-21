"""One small, CPU-only model shared by the benchmark and the archive assistant."""

import hashlib
import json
import os
import time
from functools import lru_cache
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab"
CONFIG = json.loads((LAB / "model.json").read_text())
WEIGHTS = Path(os.environ.get("REVISIT_MODEL", LAB / CONFIG["file"]))
LOCK = Lock()


def verify(path: Path) -> None:
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != CONFIG["sha256"]:
            raise ValueError("Unexpected model checksum")


@lru_cache(maxsize=1)
def model():
    from llama_cpp import Llama

    verify(WEIGHTS)
    return Llama(
        model_path=str(WEIGHTS),
        n_ctx=2048,
        n_threads=2,
        n_gpu_layers=0,
        seed=42,
        verbose=False,
    )


def generate(prompt: str, source: str, limit: int, allowed: list[str]) -> dict:
    with LOCK:
        from llama_cpp import LlamaGrammar

        llm = model()
        started = time.perf_counter()
        # ChatML is the template of the pinned Qwen model.
        clean = source.replace("<|", "< |")
        text = f"<|im_start|>system\n{prompt.strip()}<|im_end|>\n<|im_start|>user\n{clean}<|im_end|>\n<|im_start|>assistant\n"
        # Restrict decoding to possible labels or source spans, never to gold labels.
        import json

        grammar = "root ::= " + " | ".join(
            json.dumps(s, ensure_ascii=False) for s in allowed
        )
        choices = LlamaGrammar.from_string(grammar, verbose=False)
        out = llm(
            text,
            grammar=choices,
            max_tokens=limit,
            temperature=0,
            stop=["<|im_end|>", "\n"],
        )
        return {
            "text": out["choices"][0]["text"].strip(),
            "seconds": round(time.perf_counter() - started, 5),
            **out["usage"],
        }


if __name__ == "__main__":
    import subprocess

    if not WEIGHTS.exists():
        url = "https://huggingface.co/{repo}/resolve/{revision}/{file}".format(**CONFIG)
        partial = WEIGHTS.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "--fail",
                "--location",
                "--retry",
                "3",
                "--max-time",
                "600",
                "--output",
                str(partial),
                url,
            ],
            check=True,
        )
        verify(partial)
        partial.replace(WEIGHTS)
    verify(WEIGHTS)
    print("Verified", CONFIG["file"])
