"""Inferensi timbre lokal. Dijalankan oleh interpreter khusus Seed-VC."""

import argparse
import json
import sys
import time
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1] / "runtime/seedvc"
UPSTREAM = RUNTIME / "upstream"
MODELS = RUNTIME / "models"
sys.path.insert(0, str(UPSTREAM))

import numpy as np
import soundfile as sf
import torch
from hydra.utils import instantiate
from omegaconf import OmegaConf
from modules.v2.vc_wrapper import VoiceConversionWrapper


class FileConverter(VoiceConversionWrapper):
    """Gunakan overlap-add upstream dan ambil PCM terakhir tanpa enkode MP3."""

    def _stream_wave_chunks(self, *args):
        frames, previous, done, _, pcm = super()._stream_wave_chunks(*args[:-1], False)
        # Generator upstream meneruskan hasil hanya jika chunk memiliki penanda.
        return frames, previous, done, b"", pcm


def load_model(device):
    cfg = OmegaConf.load(UPSTREAM / "configs/v2/vc_wrapper.yaml")
    cfg.content_extractor_wide.tokenizer_name = str(MODELS / "tokenizer")
    cfg.content_extractor_wide.ssl_model_name = str(MODELS / "hubert")
    cfg.vocoder.pretrained_model_name_or_path = str(MODELS / "vocoder")
    # Konversi timbre menggunakan encoder wide dan CFM. AR khusus mode gaya.
    model = FileConverter(
        sr=cfg.sr, hop_size=cfg.hop_size, mel_fn=instantiate(cfg.mel_fn),
        cfm=instantiate(cfg.cfm), cfm_length_regulator=instantiate(cfg.cfm_length_regulator),
        content_extractor_wide=instantiate(cfg.content_extractor_wide),
        style_encoder=instantiate(cfg.style_encoder), vocoder=instantiate(cfg.vocoder),
        content_extractor_narrow=None, ar=None, ar_length_regulator=None,
    )
    def weights(path):
        return torch.load(path, map_location="cpu", weights_only=True)

    core = weights(MODELS / "seed/v2/cfm_small.pth")["net"]
    model.cfm.load_state_dict(model.strip_prefix(core["cfm"]), strict=False)
    model.cfm_length_regulator.load_state_dict(model.strip_prefix(core["length_regulator"]), strict=False)
    # Bobot ASTRAL hanya melengkapi encoder HuBERT yang sudah dimuat.
    missing, unexpected = model.content_extractor_wide.load_state_dict(
        weights(MODELS / "astral/bsq2048/bsq2048_light.pth"), strict=False
    )
    if unexpected or any(not key.startswith("ssl_model.") for key in missing):
        raise RuntimeError("Bobot encoder karakter tidak cocok dengan konfigurasi.")
    model.style_encoder.load_state_dict(weights(UPSTREAM / "campplus_cn_common.bin"))
    model.vocoder.remove_weight_norm()
    return model.eval().to(device)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    start = time.perf_counter()
    model = load_model(device)
    loaded = time.perf_counter()
    wave = None
    for _, pcm in model.convert_voice_with_streaming(
        str(args.source), str(args.reference), diffusion_steps=25, convert_style=False,
        device=device, dtype=torch.float16 if device.type == "cuda" else torch.float32,
    ):
        if pcm is not None:
            wave = pcm
    if wave is None or not np.isfinite(wave).all() or not np.any(wave):
        raise RuntimeError("Model menghasilkan audio kosong atau tidak valid.")
    sf.write(args.output, wave, model.sr, subtype="FLOAT")
    print(json.dumps({
        "device": str(device), "load_s": round(loaded - start, 2),
        "convert_s": round(time.perf_counter() - loaded, 2),
        "cuda_reserved_mib": round(torch.cuda.max_memory_reserved() / 2**20) if device.type == "cuda" else 0,
    }), flush=True)


if __name__ == "__main__":
    main()
