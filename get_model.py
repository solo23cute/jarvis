"""Install a GGUF model into Jarvis's own data folder.

Set JARVIS_MODEL_REPO and JARVIS_MODEL_FILE, or enter the Hugging Face
repository and filename when prompted. Jarvis renames the installed copy to
a neutral local filename and loads it through its embedded runtime.
"""
import os


def main():
    from model_profiles import install_local_model
    repo_id = os.environ.get("JARVIS_MODEL_REPO", "").strip()
    filename = os.environ.get("JARVIS_MODEL_FILE", "").strip()
    if not repo_id:
        repo_id = input("Hugging Face model repository (owner/name): ").strip()
    if not filename:
        filename = input("GGUF filename from that repository: ").strip()
    if not repo_id or not filename:
        print("No model was selected. Jarvis can still start with its fallback brain.")
        return
    answer = input("Download this model into Jarvis now? (yes/no): ").strip().lower()
    if answer not in ("y", "yes"):
        print("No download was started.")
        return
    result = install_local_model(repo_id=repo_id, filename=filename, approved=True)
    print(result)


if __name__ == "__main__":
    main()
