"""Siapkan bobot inferensi timbre V2. Skrip setup ini hanya mengunduh aset model."""

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

DEST = Path(__file__).resolve().parents[1] / "runtime/seedvc/models"
MODELS = (
    ("hubert", "facebook/hubert-large-ll60k", "ff022d095678a2995f3c49bab18a96a9e553f782",
     ["config.json", "preprocessor_config.json", "pytorch_model.bin"]),
    ("tokenizer", "openai/whisper-small", "973afd24965f72e36ca33b3055d56a652f456b4d",
     ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "added_tokens.json", "merges.txt", "vocab.json", "normalizer.json"]),
    ("vocoder", "nvidia/bigvgan_v2_22khz_80band_256x", "633ff708ed5b74903e86ff1298cf4a98e921c513",
     ["config.json", "bigvgan_generator.pt"]),
    ("seed", "Plachta/Seed-VC", "257283f9f41585055e8f858fba4fd044e5caed6e", ["v2/cfm_small.pth"]),
    ("astral", "Plachta/ASTRAL-quantization", "4a2e9679f76eb03753adc8c503e3c23bb9c22f26", ["bsq2048/bsq2048_light.pth"]),
)


def fetch(group):
    folder, repo, revision, filenames = group
    with urlopen(f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true", timeout=60) as response:
        metadata = {f["rfilename"]: f for f in json.load(response)["siblings"]}
    for name in filenames:
        path = DEST / folder / name
        info = metadata[name]
        def valid(file):
            if not file.exists() or file.stat().st_size != info["size"]:
                return False
            with file.open("rb") as handle:
                if "lfs" in info:
                    return hashlib.file_digest(handle, "sha256").hexdigest() == info["lfs"]["sha256"]
                payload = handle.read()
                return hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest() == info["blobId"]
        if valid(path):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(path.suffix + ".part")
        if partial.exists() and partial.stat().st_size >= info["size"] and not valid(partial):
            partial.unlink()
        print(f"Menyiapkan {folder}/{name} ({info['size']:,} byte)", flush=True)
        if not valid(partial):
            subprocess.run(["curl.exe", "--fail", "--location", "--silent", "--show-error",
                            "--retry", "4", "--retry-all-errors", "--connect-timeout", "30", "--continue-at", "-",
                            "--output", str(partial), f"https://huggingface.co/{repo}/resolve/{revision}/{name}"], check=True)
        if not valid(partial):
            raise RuntimeError(f"Verifikasi berkas gagal: {partial}")
        partial.replace(path)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch, MODELS))
