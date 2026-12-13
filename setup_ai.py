"""Optional local chat setup for Windows x64 and CPython 3.13."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
MODEL = ENGINE / "qwen.gguf"
URL = ("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/"
       "resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf")
SHA256 = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"


def verify(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise SystemExit("Model checksum mismatch. Check the file before retrying.")


def main():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13) or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit Python 3.13 on Windows x64.")
    ENGINE.mkdir(exist_ok=True)
    if MODEL.exists():
        verify(MODEL)
    else:
        print("Downloading Qwen2.5 0.5B Instruct (about 491 MB)...")
        with tempfile.TemporaryDirectory(dir=ENGINE) as directory:
            temp = Path(directory) / "download"
            with urllib.request.urlopen(URL, timeout=120) as source, temp.open("wb") as target:
                shutil.copyfileobj(source, target)
            verify(temp)
            temp.rename(MODEL)
    if not (ENGINE / "compat" / "llama_cpp" / "__init__.py").exists():
        subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(ENGINE / "compat"),
                        "--only-binary=:all:", "--no-deps",
                        "--index-url", "https://abetlen.github.io/llama-cpp-python/whl/cpu",
                        "llama-cpp-python==0.3.18"], check=True)
    if not (ENGINE / "diskcache" / "__init__.py").exists():
        subprocess.run([sys.executable, "-m", "pip", "install", "--target", str(ENGINE),
                        "--no-deps", "diskcache==5.6.3"], check=True)
    import features
    print("Local chat check:", features.chat('["What is two plus two?"]'))


if __name__ == "__main__":
    main()
