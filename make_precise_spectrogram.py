import argparse
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def load_wav_left(path):
    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        fs = wf.getframerate()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())

    if sampwidth == 2:
        data = np.frombuffer(frames, dtype=np.int16).astype(np.float64) / 32768.0
    elif sampwidth == 4:
        data = np.frombuffer(frames, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        raise RuntimeError(f"Unsupported WAV sample width: {sampwidth}")

    data = data.reshape(-1, channels)
    return data[:, 0], fs


def stft_power(x, fs, nperseg=4096, hop=1024):
    window = np.hanning(nperseg)
    n_frames = 1 + max(0, (len(x) - nperseg) // hop)
    spec = np.empty((nperseg // 2 + 1, n_frames), dtype=np.float64)

    for i in range(n_frames):
        start = i * hop
        seg = x[start:start + nperseg]
        seg = seg - np.mean(seg)
        seg = seg * window
        fft = np.fft.rfft(seg)
        spec[:, i] = np.abs(fft) ** 2

    freqs = np.fft.rfftfreq(nperseg, 1.0 / fs)
    times = (np.arange(n_frames) * hop + nperseg / 2) / fs
    return freqs, times, spec


def colorize(norm):
    anchors = np.array(
        [
            [0.00, 0, 0, 0],
            [0.10, 18, 8, 48],
            [0.25, 34, 12, 96],
            [0.45, 90, 0, 120],
            [0.60, 170, 0, 40],
            [0.75, 255, 90, 0],
            [0.90, 255, 210, 0],
            [1.00, 255, 255, 255],
        ],
        dtype=np.float64,
    )

    out = np.zeros(norm.shape + (3,), dtype=np.uint8)
    x = norm.astype(np.float64)
    for i in range(len(anchors) - 1):
        x0, r0, g0, b0 = anchors[i]
        x1, r1, g1, b1 = anchors[i + 1]
        mask = (x >= x0) & (x <= x1 if i == len(anchors) - 2 else x < x1)
        if not np.any(mask):
            continue
        t = (x[mask] - x0) / (x1 - x0 + 1e-12)
        out[mask, 0] = np.round(r0 + t * (r1 - r0)).astype(np.uint8)
        out[mask, 1] = np.round(g0 + t * (g1 - g0)).astype(np.uint8)
        out[mask, 2] = np.round(b0 + t * (b1 - b0)).astype(np.uint8)
    return out


def render_spectrogram(path, out_path, max_freq_hz, guides_hz):
    x, fs = load_wav_left(path)
    freqs, times, power = stft_power(x, fs)
    keep = freqs <= max_freq_hz
    freqs = freqs[keep]
    power = power[keep, :]

    db = 10.0 * np.log10(power + 1e-12)
    lo = np.percentile(db, 5)
    hi = np.percentile(db, 99.7)
    norm = np.clip((db - lo) / (hi - lo + 1e-12), 0.0, 1.0)
    img_rgb = colorize(norm[::-1, :])

    heatmap = Image.fromarray(img_rgb, mode="RGB").resize((1600, 900), Image.Resampling.BICUBIC)
    canvas = Image.new("RGB", (1900, 1060), "white")
    canvas.paste(heatmap, (180, 60))
    draw = ImageDraw.Draw(canvas)

    plot_left = 180
    plot_top = 60
    plot_w = 1600
    plot_h = 900
    duration = len(x) / fs

    draw.rectangle([plot_left, plot_top, plot_left + plot_w, plot_top + plot_h], outline="black", width=2)
    draw.text((plot_left, 20), f"Precise Spectrogram: {path.name}", fill="black")
    draw.text((plot_left + plot_w // 2 - 20, 980), "Time / s", fill="black")
    draw.text((25, plot_top + plot_h // 2), "Frequency / Hz", fill="black")

    for i in range(11):
        t = duration * i / 10.0
        xpix = plot_left + plot_w * i / 10.0
        draw.text((xpix - 12, plot_top + plot_h + 10), f"{t:.1f}", fill="black")

    for i in range(10):
        f = max_freq_hz * i / 9.0
        ypix = plot_top + plot_h - plot_h * f / max_freq_hz
        draw.text((80, ypix - 7), f"{int(round(f))}", fill="black")

    for f in guides_hz:
        if f < 0 or f > max_freq_hz:
            continue
        ypix = plot_top + plot_h - plot_h * f / max_freq_hz
        for x0 in range(plot_left, plot_left + plot_w, 18):
            draw.line([(x0, ypix), (min(x0 + 10, plot_left + plot_w), ypix)], fill=(0, 255, 255), width=1)
        draw.text((plot_left + plot_w + 10, ypix - 7), f"{int(f)}", fill=(0, 110, 110))

    canvas.save(out_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-freq", type=float, default=9000.0)
    parser.add_argument("--guides", type=str, default="500,1000,1100,1200,1300,1400,1500,1600,1700,1800,1900,2000,2100,2200,2300")
    args = parser.parse_args()

    guides = [float(x) for x in args.guides.split(",") if x.strip()]
    render_spectrogram(Path(args.audio), Path(args.out), args.max_freq, guides)


if __name__ == "__main__":
    main()
