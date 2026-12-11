"""Run local Hybrid Demucs in the isolated PyTorch runtime."""

import argparse

import soundfile as sf
import torch
import torchaudio


def retain_dialogue(vocals, model, rate):
    """Use a speech estimate to mask the original stereo vocal stem."""
    mono = vocals.mean(dim=0, keepdim=True)
    speech_input = torchaudio.functional.resample(mono, rate, model.sample_rate)
    speech = model(speech_input[None])[0, 0]
    cleaned = torchaudio.functional.resample(speech, model.sample_rate, rate)[:mono.shape[-1]]
    cleaned = torch.nn.functional.pad(cleaned, (0, mono.shape[-1] - cleaned.numel()))
    fft, hop = 2048, 512
    window = torch.hann_window(fft)

    def spectrum(signal):
        return torch.stft(signal, fft, hop_length=hop, window=window, return_complex=True)

    original = spectrum(mono[0])
    enhanced = spectrum(cleaned)
    raw_magnitude = original.abs()
    # Smooth the speech estimate across adjacent time-frequency bins.
    def smooth(values):
        return torch.nn.functional.avg_pool2d(
            values[None, None], (3, 5), stride=1, padding=(1, 2), count_include_pad=False
        )[0, 0]

    ratio = smooth(enhanced.abs()) / smooth(raw_magnitude).clamp_min(1e-6)
    speech_bins = min(ratio.shape[0], int(7100 * fft / rate))
    gain = ratio[:speech_bins].clamp(.12, 1)
    # Use the speech activity to guide frequencies outside the denoiser bandwidth.
    high_band = gain[int(4500 * fft / rate):].mean(dim=0, keepdim=True)
    gain = torch.cat((gain, high_band.expand(ratio.shape[0] - speech_bins, -1)), dim=0)
    return torch.istft(spectrum(vocals) * gain, fft, hop_length=hop,
                       window=window, length=vocals.shape[-1])

@torch.inference_mode()
def separate(source, destination, *, dialogue=False):
    torch.set_num_threads(4)
    bundle = torchaudio.pipelines.HDEMUCS_HIGH_MUSDB
    audio, rate = sf.read(source, dtype="float32", always_2d=True)
    waveform = torch.from_numpy(audio.T.copy())
    if waveform.shape[0] == 1:
        waveform = waveform.repeat(2, 1)
    waveform = torchaudio.functional.resample(waveform, rate, bundle.sample_rate)
    model = bundle.get_model().eval()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    length = waveform.shape[-1]
    block = 4 * bundle.sample_rate
    overlap = bundle.sample_rate // 2
    voice = torch.zeros_like(waveform)
    weights = torch.zeros(length)
    vocal_index = model.sources.index("vocals")
    dialogue_model = None
    if dialogue:
        from denoiser.pretrained import dns64

        dialogue_model = dns64().eval()
    for start in range(0, length, block - overlap):
        end = min(start + block, length)
        clip = waveform[:, start:end]
        padded = torch.nn.functional.pad(clip, (0, block - clip.shape[-1]))
        try:
            estimate = model(padded.to(device)[None, :])[0, vocal_index, :, :end-start].cpu()
        except torch.cuda.OutOfMemoryError:
            if device.type == "cpu":
                raise
            device = torch.device("cpu")
            model.to(device)
            torch.cuda.empty_cache()
            estimate = model(padded[None, :])[0, vocal_index, :, :end-start]
        if dialogue_model is not None:
            unpadded = estimate.shape[-1]
            estimate = torch.nn.functional.pad(estimate, (0, max(0, 2048 - unpadded)))
            estimate = retain_dialogue(estimate, dialogue_model, bundle.sample_rate)[:, :unpadded]
        fade = torch.ones(end - start)
        if start:
            fade[:overlap] = torch.linspace(0, 1, overlap)
        if end < length:
            fade[-overlap:] = torch.linspace(1, 0, overlap)
        voice[:, start:end] += estimate * fade
        weights[start:end] += fade
        if end == length:
            break
    voice /= weights.clamp_min(1e-6)
    sf.write(destination, voice.T.numpy(), bundle.sample_rate, subtype="FLOAT")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("destination")
    parser.add_argument("--dialogue", action="store_true")
    args = parser.parse_args()
    separate(args.source, args.destination, dialogue=args.dialogue)
