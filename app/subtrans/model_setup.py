"""Komut satırından model yönetimi:  python -m app.subtrans.model_setup [--remove]"""
import sys

from .model_manager import download, is_installed, model_dir, remove

if __name__ == "__main__":
    if "--remove" in sys.argv:
        remove()
        print("Model silindi.")
    elif is_installed():
        print(f"Zaten kurulu: {model_dir()}")
    else:
        download(lambda pct, msg: print(f"%{pct} {msg}"))
        print(f"Hazır: {model_dir()}")
