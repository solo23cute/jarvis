"""Download Jarvis's chat model (free, about 4.7 GB, runs on your computer). Run once:

    python get_model.py

Needs: pip install huggingface_hub (already in requirements.txt). No account required.
The model is saved to ~/jarvis_models, where Jarvis looks for it by default.
"""
from pathlib import Path

from config import LLAMA_MODEL_PATH

REPO = "bartowski/Qwen2.5-Coder-7B-Instruct-GGUF"
FILENAME = "Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf"


def main():
    from huggingface_hub import hf_hub_download
    target_dir = Path(LLAMA_MODEL_PATH).parent
    target_dir.mkdir(parents=True, exist_ok=True)
    if LLAMA_MODEL_PATH.exists():
        print(f"Already have {LLAMA_MODEL_PATH}")
        return
    print(f"Downloading {FILENAME} into {target_dir} (about 4.7 GB, this can take a while)...")
    path = hf_hub_download(repo_id=REPO, filename=FILENAME, local_dir=str(target_dir))
    print(f"Done: {path}")
    print("Next: pip install llama-cpp-python, then python main.py --check")


if __name__ == "__main__":
    main()
