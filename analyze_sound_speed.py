import argparse
import csv
import json
import math
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def db_to_linear(db):
    return 10 ** (db / 20.0)


def wrap_to_pi(x):
    return (x + np.pi) % (2 * np.pi) - np.pi


def parabolic_peak(y, idx):
    if idx <= 0 or idx >= len(y) - 1:
        return float(idx)
    y0 = y[idx - 1]
    y1 = y[idx]
    y2 = y[idx + 1]
    denom = y0 - 2 * y1 + y2
    if abs(denom) < 1e-12:
        return float(idx)
    return idx + 0.5 * (y0 - y2) / denom


def apply_fade(sig, fs, fade_in_s, fade_out_s):
    out = sig.copy()
    n_in = int(round(fade_in_s * fs))
    n_out = int(round(fade_out_s * fs))
    if n_in > 0:
        w = 0.5 * (1 - np.cos(np.pi * np.arange(n_in) / n_in))
        out[:n_in] *= w
    if n_out > 0:
        w = 0.5 * (1 + np.cos(np.pi * np.arange(n_out) / n_out))
        out[-n_out:] *= w
    return out


def make_chirp(fs, f0, f1, duration_s, dbfs):
    t = np.arange(int(round(duration_s * fs)), dtype=np.float64) / fs
    phase = 2 * np.pi * (f0 * t + 0.5 * (f1 - f0) * (t ** 2) / duration_s)
    sig = db_to_linear(dbfs) * np.sin(phase)
    return apply_fade(sig, fs, 0.005, 0.005)


def build_default_manifest():
    blocks = []
    block_dur = 0.08 + 0.15 + 1.2 + 0.15
    test_start = 10.3
    for idx, freq in enumerate(range(1000, 2400, 100)):
        block_start = test_start + idx * block_dur
        tone_start = block_start + 0.23
        blocks.append(
            {
                "index": idx,
                "frequency": freq,
                "chirp_start": block_start,
                "chirp_duration": 0.08,
                "guard1_start": block_start + 0.08,
                "guard1_duration": 0.15,
                "tone_start": tone_start,
                "tone_duration": 1.2,
                "analysis_start": tone_start + 0.25,
                "analysis_end": tone_start + 0.95,
            }
        )
    return {
        "sample_rate": 48000,
        "main_tone_amplitude_dbfs": -12.0,
        "guard_amplitude_dbfs": -40.0,
        "calibration_chirps": [
            {
                "index": idx,
                "start_time": 1.0 + 0.3 * idx,
                "duration": 0.08,
                "f0": 300,
                "f1": 6000,
            }
            for idx in range(5)
        ],
        "move_gap": {
            "start_time": 2.28,
            "duration": 8.0,
        },
        "blocks": blocks,
    }


def probe_audio(path):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_streams",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    info = json.loads(proc.stdout)
    audio_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not audio_streams:
        raise RuntimeError("No audio stream found")
    stream = audio_streams[0]
    return {
        "codec_name": stream.get("codec_name"),
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "bits_per_sample": int(stream.get("bits_per_sample", 0) or 0),
    }


def load_audio(path):
    path = Path(path)
    meta = probe_audio(path)
    if path.suffix.lower() == ".wav" and meta["codec_name"] in {"pcm_s16le", "pcm_s24le", "pcm_s32le"}:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            fs = wf.getframerate()
            sampwidth = wf.getsampwidth()
            frames = wf.readframes(wf.getnframes())
        dtype_map = {2: np.int16, 3: None, 4: np.int32}
        if sampwidth == 3:
            raw = np.frombuffer(frames, dtype=np.uint8)
            raw = raw.reshape(-1, 3)
            signed = raw[:, 0].astype(np.int32) | (raw[:, 1].astype(np.int32) << 8) | (raw[:, 2].astype(np.int32) << 16)
            signed = np.where(signed & 0x800000, signed - 0x1000000, signed)
            audio = signed.astype(np.float64) / (2 ** 23)
            audio = audio.reshape(-1, channels)
        else:
            dtype = dtype_map.get(sampwidth)
            if dtype is None:
                raise RuntimeError(f"Unsupported WAV sample width: {sampwidth}")
            audio = np.frombuffer(frames, dtype=dtype).reshape(-1, channels).astype(np.float64)
            audio /= float(np.iinfo(dtype).max + 1)
        return audio, fs, meta

    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-ac",
        "2",
        "-ar",
        str(meta["sample_rate"]),
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    audio = np.frombuffer(proc.stdout, dtype=np.float32)
    if audio.size % 2 != 0:
        audio = audio[:-1]
    audio = audio.reshape(-1, 2).astype(np.float64)
    meta["channels"] = 2
    return audio, meta["sample_rate"], meta


def compute_audio_quality(audio):
    if audio.ndim != 2:
        raise RuntimeError("Audio is not 2-D")
    if audio.shape[1] < 2:
        raise RuntimeError("Audio is not stereo")
    left = audio[:, 0]
    right = audio[:, 1]
    corr = float(np.corrcoef(left, right)[0, 1])
    return {
        "max_abs": float(np.max(np.abs(audio))),
        "corr_lr": corr,
        "mean_abs_l": float(np.mean(np.abs(left))),
        "mean_abs_r": float(np.mean(np.abs(right))),
        "pseudo_stereo_risk": bool(corr > 0.9995),
        "clipping_risk": bool(np.max(np.abs(audio)) > 0.98),
    }


def find_top_peaks(values, min_distance_samples, min_value):
    work = values.copy()
    peaks = []
    while True:
        idx = int(np.argmax(work))
        val = float(work[idx])
        if val < min_value:
            break
        peaks.append((idx, val))
        lo = max(0, idx - min_distance_samples)
        hi = min(len(work), idx + min_distance_samples + 1)
        work[lo:hi] = 0.0
    return peaks


def matched_filter_abs(signal, template):
    return np.abs(np.correlate(signal, template, mode="valid"))


def autodetect_anchor(audio, fs, manifest):
    mono = np.mean(audio[:, :2], axis=1).astype(np.float64)
    mono -= np.mean(mono)
    cal = manifest["calibration_chirps"][0]
    template = make_chirp(fs, cal["f0"], cal["f1"], cal["duration"], -12.0)
    template -= np.mean(template)
    corr = matched_filter_abs(mono, template)
    peaks = find_top_peaks(corr, int(round(0.2 * fs)), max(3.0, 0.2 * float(np.max(corr))))
    if len(peaks) < 5:
        raise RuntimeError("Could not detect enough calibration chirp peaks")

    peak_times = np.array([idx / fs for idx, _ in peaks], dtype=np.float64)
    peak_vals = np.array([val for _, val in peaks], dtype=np.float64)
    offsets = np.array([entry["start_time"] for entry in manifest["calibration_chirps"]], dtype=np.float64)

    best = None
    for peak_time in peak_times:
        for off in offsets:
            anchor = peak_time - off
            score = 0.0
            matched = 0
            err_sum = 0.0
            for expected in offsets:
                target = anchor + expected
                j = int(np.argmin(np.abs(peak_times - target)))
                err = abs(float(peak_times[j] - target))
                if err < 0.05:
                    score += float(peak_vals[j]) * (1.0 - err / 0.05)
                    matched += 1
                    err_sum += err
            candidate = (matched, score, -err_sum, anchor)
            if best is None or candidate > best:
                best = candidate

    matched, _, _, anchor = best
    if matched < 4:
        raise RuntimeError("Calibration chirp pattern not found reliably")
    return float(anchor), template


def estimate_noise_floor(signal):
    abs_sig = np.abs(signal)
    return float(np.percentile(abs_sig, 35))


def matched_arrival(signal, template, center_idx, local_half_width):
    corr = matched_filter_abs(signal, template)
    lo = max(0, int(center_idx - local_half_width))
    hi = min(len(corr), int(center_idx + local_half_width) + 1)
    if lo >= hi:
        idx = int(np.argmax(corr))
        return float(idx), float(corr[idx]), corr
    local = corr[lo:hi]
    idx_local = int(np.argmax(local))
    idx = lo + idx_local
    return parabolic_peak(corr, idx), float(corr[idx]), corr


def gcc_phat(x, y, maxlag):
    n = len(x) + len(y) - 1
    nfft = 1 << (n - 1).bit_length()
    X = np.fft.rfft(x, nfft)
    Y = np.fft.rfft(y, nfft)
    G = X * np.conj(Y)
    G /= np.maximum(np.abs(G), 1e-12)
    cc = np.fft.irfft(G, nfft)
    cc = np.concatenate([cc[-maxlag:], cc[: maxlag + 1]])
    idx = int(np.argmax(np.abs(cc)))
    return idx - maxlag, float(cc[idx])


def xcorr_lag(x, y, maxlag):
    cc = np.correlate(x, y, mode="full")
    center = len(y) - 1
    lo = max(0, center - maxlag)
    hi = min(len(cc), center + maxlag + 1)
    local = cc[lo:hi]
    idx_local = int(np.argmax(np.abs(local)))
    idx = lo + idx_local
    lag = idx - center
    return lag, float(local[idx_local])


def estimate_chirp_delay(left, right, fs, expected_time, template, search_pad_s, local_refine_s):
    seg_start = max(0, int(round((expected_time - search_pad_s) * fs)))
    seg_end = min(len(left), int(round((expected_time + search_pad_s + len(template) / fs) * fs)))
    seg_l = left[seg_start:seg_end]
    seg_r = right[seg_start:seg_end]
    seg_m = 0.5 * (seg_l + seg_r)
    corr_m = matched_filter_abs(seg_m, template)
    idx_m = int(np.argmax(corr_m))
    local_half_width = int(round(local_refine_s * fs))
    idx_l, peak_l, corr_l = matched_arrival(seg_l, template, idx_m, local_half_width)
    idx_r, peak_r, corr_r = matched_arrival(seg_r, template, idx_m, local_half_width)

    chirp_len = len(template)
    common_start = int(round(idx_m))
    if common_start + chirp_len > len(seg_l):
        common_start = max(0, len(seg_l) - chirp_len)
    win_l = seg_l[common_start:common_start + chirp_len]
    win_r = seg_r[common_start:common_start + chirp_len]

    lag_gcc, _ = gcc_phat(win_r, win_l, maxlag=int(round(0.0015 * fs)))
    lag_xcorr, _ = xcorr_lag(win_r, win_l, maxlag=int(round(0.0015 * fs)))
    tau_matched_s = (idx_r - idx_l) / fs
    tau_gcc_s = lag_gcc / fs
    tau_xcorr_s = lag_xcorr / fs
    mono_time_s = (seg_start + idx_m) / fs
    return {
        "matched_tau_s": float(tau_matched_s),
        "gcc_tau_s": float(tau_gcc_s),
        "xcorr_tau_s": float(tau_xcorr_s),
        "matched_minus_gcc_us": float((tau_matched_s - tau_gcc_s) * 1e6),
        "peak_l": peak_l,
        "peak_r": peak_r,
        "mono_detect_time_s": mono_time_s,
        "peak_balance_db": float(20 * np.log10((peak_r + 1e-12) / (peak_l + 1e-12))),
    }


def lockin_complex(sig, fs, freq, idx_start, idx_end):
    seg = sig[idx_start:idx_end]
    n = len(seg)
    if n < 8:
        return 0j
    window = np.hanning(n)
    ref = np.exp(-1j * 2 * np.pi * freq * np.arange(n) / fs)
    return np.sum(seg * window * ref)


def estimate_tone_metrics(left, right, fs, freq, t_start, t_end):
    idx_start = max(0, int(round(t_start * fs)))
    idx_end = min(len(left), int(round(t_end * fs)))
    amp_l = lockin_complex(left, fs, freq, idx_start, idx_end)
    amp_r = lockin_complex(right, fs, freq, idx_start, idx_end)
    wrapped_phase = float(np.angle(amp_r * np.conj(amp_l)))

    def estimate_snr(sig):
        target = abs(lockin_complex(sig, fs, freq, idx_start, idx_end))
        refs = []
        for df in (-40, -30, -20, 20, 30, 40):
            refs.append(abs(lockin_complex(sig, fs, freq + df, idx_start, idx_end)))
        noise = float(np.median(refs) + 1e-12)
        return float(20 * np.log10((target + 1e-12) / noise))

    snr_l = estimate_snr(left)
    snr_r = estimate_snr(right)
    return {
        "amplitude_l": float(abs(amp_l)),
        "amplitude_r": float(abs(amp_r)),
        "snr_l_db": snr_l,
        "snr_r_db": snr_r,
        "wrapped_phase_rad": wrapped_phase,
        "complex_l": amp_l,
        "complex_r": amp_r,
    }


def circular_phase_search(freqs, wrapped_phases, valid_mask, weights, tau_prior_s):
    if np.sum(valid_mask) < 4:
        return None
    f = freqs[valid_mask]
    phi = wrapped_phases[valid_mask]
    w = weights[valid_mask]
    tau_grid = np.linspace(tau_prior_s - 0.0010, tau_prior_s + 0.0010, 4001)
    best = None
    for tau in tau_grid:
        z = np.exp(1j * (phi + 2 * np.pi * f * tau))
        z_mean = np.sum(w * z) / np.sum(w)
        intercept = float(np.angle(z_mean))
        residuals = wrap_to_pi(phi + 2 * np.pi * f * tau - intercept)
        tight = np.abs(residuals) < 0.6
        count = int(np.sum(tight))
        mean_abs = float(np.mean(np.abs(residuals[tight]))) if count > 0 else 99.0
        total_abs = float(np.mean(np.abs(residuals)))
        candidate = (count, -mean_abs, -total_abs, -abs(tau - tau_prior_s), tau, intercept)
        if best is None or candidate > best:
            best = candidate
    _, _, _, _, tau_best, intercept_best = best
    residuals = wrap_to_pi(phi + 2 * np.pi * f * tau_best - intercept_best)
    tight = np.abs(residuals) < 0.6
    return {
        "tau_best_s": float(tau_best),
        "intercept_rad": float(intercept_best),
        "residuals_rad": residuals,
        "tight_mask": tight,
    }


def weighted_linear_fit(x, y, w):
    X = np.column_stack([x, np.ones_like(x)])
    sw = np.sqrt(w)
    Xw = X * sw[:, None]
    yw = y * sw
    coeffs, _, _, _ = np.linalg.lstsq(Xw, yw, rcond=None)
    y_hat = X @ coeffs
    residuals = y - y_hat
    dof = max(1, len(x) - 2)
    sigma2 = float(np.sum(w * residuals ** 2) / dof)
    cov = sigma2 * np.linalg.inv(Xw.T @ Xw)
    slope, intercept = coeffs
    slope_stderr = math.sqrt(max(0.0, cov[0, 0]))
    ss_res = float(np.sum((y - y_hat) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return {
        "slope": float(slope),
        "intercept": float(intercept),
        "slope_stderr": float(slope_stderr),
        "r2": float(r2),
        "residuals": residuals,
        "y_hat": y_hat,
    }


def fit_phase_with_prior(freqs, tone_rows, tau_prior_s, snr_threshold_db):
    wrapped = np.array([row["wrapped_phase_rad"] for row in tone_rows], dtype=np.float64)
    snr_min = np.array([min(row["snr_l_db"], row["snr_r_db"]) for row in tone_rows], dtype=np.float64)
    valid_mask = snr_min >= snr_threshold_db
    weights = np.clip(snr_min, 1.0, None)
    circ = circular_phase_search(freqs, wrapped, valid_mask, weights, tau_prior_s)
    if circ is None:
        return None

    unwrapped = np.zeros_like(wrapped)
    for i, freq in enumerate(freqs):
        pred = -2 * np.pi * freq * circ["tau_best_s"] + circ["intercept_rad"]
        k = round((pred - wrapped[i]) / (2 * np.pi))
        unwrapped[i] = wrapped[i] + 2 * np.pi * k

    fit_mask = valid_mask.copy()
    fit_mask[valid_mask] &= circ["tight_mask"]
    if np.sum(fit_mask) < 6:
        residuals = wrap_to_pi(wrapped + 2 * np.pi * freqs * circ["tau_best_s"] - circ["intercept_rad"])
        fit_mask = valid_mask & (np.abs(residuals) < 1.0)
    if np.sum(fit_mask) < 4:
        fit_mask = valid_mask

    fit = weighted_linear_fit(freqs[fit_mask], unwrapped[fit_mask], weights[fit_mask])
    tau_phase_s = -fit["slope"] / (2 * np.pi)
    tau_phase_stderr_s = fit["slope_stderr"] / (2 * np.pi)
    full_pred = fit["slope"] * freqs + fit["intercept"]
    phase_residuals = unwrapped - full_pred
    return {
        "wrapped_phase_rad": wrapped,
        "unwrapped_phase_rad": unwrapped,
        "fit_mask": fit_mask,
        "weights": weights,
        "snr_min_db": snr_min,
        "tau_phase_s": float(tau_phase_s),
        "tau_phase_stderr_s": float(tau_phase_stderr_s),
        "r2": float(fit["r2"]),
        "slope": fit["slope"],
        "intercept": fit["intercept"],
        "phase_fit_residuals_rad": phase_residuals,
        "y_hat": full_pred,
    }


def estimate_band_uncertainty(freqs, unwrapped, weights, fit_mask):
    subsets = []
    idx = np.where(fit_mask)[0]
    if len(idx) < 6:
        return None
    subsets.append(idx)
    subsets.append(idx[freqs[idx] <= 1600])
    subsets.append(idx[freqs[idx] >= 1700])
    subsets.append(idx[1:])
    subsets.append(idx[:-1])
    for drop in idx:
        subsets.append(idx[idx != drop])

    taus = []
    for subset in subsets:
        if len(subset) < 4:
            continue
        fit = weighted_linear_fit(freqs[subset], unwrapped[subset], weights[subset])
        taus.append(-fit["slope"] / (2 * np.pi))
    if len(taus) < 2:
        return None
    taus = np.array(taus, dtype=np.float64)
    return {
        "tau_values_s": taus.tolist(),
        "std_s": float(np.std(taus, ddof=1)),
    }


def b_type_standard_uncertainty(estimate, unit, standard_uncertainty, limit_error, confidence_coefficient, source):
    if limit_error is not None:
        if confidence_coefficient <= 0:
            raise ValueError("confidence coefficient must be positive")
        u = abs(limit_error) / confidence_coefficient
        method = "B: limit_error / confidence_coefficient"
    else:
        u = abs(standard_uncertainty)
        method = "B: standard uncertainty provided directly"
    return {
        "estimate": estimate,
        "unit": unit,
        "assessment_type": "B",
        "standard_uncertainty": u,
        "limit_error": limit_error,
        "confidence_coefficient": confidence_coefficient if limit_error is not None else None,
        "method": method,
        "source": source,
    }


def make_uncertainty_component(name, quantity, assessment_type, standard_uncertainty_s, source, active=True, note=None):
    return {
        "name": name,
        "quantity": quantity,
        "assessment_type": assessment_type,
        "standard_uncertainty_s": float(standard_uncertainty_s),
        "standard_uncertainty_us": float(standard_uncertainty_s * 1e6),
        "source": source,
        "active": bool(active),
        "note": note,
    }


def classify_quality(summary):
    good = (
        summary["audio_quality"]["pseudo_stereo_risk"] is False
        and summary["phase"]["valid_freq_count"] >= 10
        and summary["phase"]["r2"] > 0.98
        and summary["chirp"]["block_primary_std_us"] < 50.0
        and summary["methods"]["abs_diff_us"] < 50.0
    )
    medium = (
        summary["phase"]["valid_freq_count"] >= 8
        and summary["phase"]["r2"] > 0.95
        and summary["methods"]["abs_diff_us"] < 150.0
    )
    if good:
        return "high"
    if medium:
        return "medium"
    return "low"


def draw_simple_plot(path, series_list, title, x_label, y_label, width=1200, height=800):
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    margin_left = 100
    margin_right = 40
    margin_top = 60
    margin_bottom = 80
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    xs = []
    ys = []
    for series in series_list:
        xs.extend(series["x"])
        ys.extend(series["y"])
    if not xs or not ys:
        img.save(path)
        return

    x_min = min(xs)
    x_max = max(xs)
    y_min = min(ys)
    y_max = max(ys)
    if x_min == x_max:
        x_max = x_min + 1.0
    if y_min == y_max:
        y_max = y_min + 1.0
    y_pad = 0.08 * (y_max - y_min)
    y_min -= y_pad
    y_max += y_pad

    def map_x(x):
        return margin_left + (x - x_min) / (x_max - x_min) * plot_w

    def map_y(y):
        return margin_top + (y_max - y) / (y_max - y_min) * plot_h

    draw.rectangle([margin_left, margin_top, margin_left + plot_w, margin_top + plot_h], outline="black", width=2)
    draw.text((margin_left, 18), title, fill="black")
    draw.text((width // 2 - 30, height - 40), x_label, fill="black")
    draw.text((18, height // 2), y_label, fill="black")

    for tick in range(6):
        x = x_min + (x_max - x_min) * tick / 5.0
        px = map_x(x)
        draw.line([(px, margin_top), (px, margin_top + plot_h)], fill=(230, 230, 230))
        draw.text((px - 20, margin_top + plot_h + 8), f"{x:.2f}", fill="black")
    for tick in range(6):
        y = y_min + (y_max - y_min) * tick / 5.0
        py = map_y(y)
        draw.line([(margin_left, py), (margin_left + plot_w, py)], fill=(230, 230, 230))
        draw.text((18, py - 8), f"{y:.1f}", fill="black")

    for series in series_list:
        points = [(map_x(x), map_y(y)) for x, y in zip(series["x"], series["y"])]
        if series.get("line", True) and len(points) > 1:
            draw.line(points, fill=series.get("color", "blue"), width=3)
        r = 4
        for px, py in points:
            draw.ellipse([px - r, py - r, px + r, py + r], fill=series.get("color", "blue"))

    img.save(path)


def render_spectrogram(audio_path, out_path):
    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        str(audio_path),
        "-lavfi",
        "showspectrumpic=s=1600x900:legend=1",
        str(out_path),
    ]
    try:
        subprocess.run(cmd, check=True)
        return True
    except subprocess.CalledProcessError:
        return False


def write_csv(path, rows, fieldnames):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_report(path, summary, chirp_rows, freq_rows):
    lines = []
    lines.append("1. File information")
    lines.append(f"   - file: {summary['audio_path']}")
    lines.append(f"   - sample_rate_hz: {summary['sample_rate_hz']}")
    lines.append(f"   - channels: {summary['channels']}")
    lines.append(f"   - codec: {summary['codec_name']}")
    lines.append(f"   - duration_s: {summary['duration_s']:.3f}")
    lines.append(f"   - max_abs: {summary['audio_quality']['max_abs']:.4f}")
    lines.append(f"   - corr_lr: {summary['audio_quality']['corr_lr']:.6f}")
    lines.append("")
    lines.append("2. Sequence localization")
    lines.append(f"   - detected_anchor_time_s: {summary['detected_anchor_time_s']:.6f}")
    lines.append(f"   - nominal_first_cal_chirp_s: {summary['detected_anchor_time_s'] + 1.0:.6f}")
    lines.append("")
    lines.append("3. Calibration")
    lines.append(f"   - use_sync_calibration: {summary['calibration']['mode_used']}")
    lines.append(f"   - tau0_us: {summary['calibration']['tau0_us']:.2f}")
    lines.append(f"   - tau0_std_us: {summary['calibration']['tau0_std_us']:.2f}")
    lines.append(f"   - quality_pass: {summary['calibration']['quality_pass']}")
    lines.append("")
    lines.append("4. Chirp delays")
    lines.append(f"   - chirp_primary_method: {summary['chirp']['primary_method']}")
    lines.append(f"   - block_tau_primary_median_us: {summary['chirp']['block_primary_median_us']:.2f}")
    lines.append(f"   - block_tau_primary_std_us: {summary['chirp']['block_primary_std_us']:.2f}")
    lines.append(f"   - block_tau_matched_median_us: {summary['chirp']['block_matched_median_us']:.2f}")
    lines.append(f"   - block_tau_gcc_median_us: {summary['chirp']['block_gcc_median_us']:.2f}")
    lines.append(f"   - block_tau_xcorr_median_us: {summary['chirp']['block_xcorr_median_us']:.2f}")
    lines.append("")
    lines.append("5. Phase result")
    lines.append(f"   - tau_phase_us: {summary['phase']['tau_phase_us']:.2f}")
    lines.append(f"   - tau_phase_corrected_us: {summary['phase']['tau_phase_corrected_us']:.2f}")
    lines.append(f"   - valid_freq_count: {summary['phase']['valid_freq_count']}")
    lines.append(f"   - fit_r2: {summary['phase']['r2']:.4f}")
    lines.append("")
    lines.append("6. Method consistency")
    lines.append(f"   - tau_chirp_corrected_us: {summary['methods']['tau_chirp_corrected_us']:.2f}")
    lines.append(f"   - tau_phase_corrected_us: {summary['methods']['tau_phase_corrected_us']:.2f}")
    lines.append(f"   - abs_method_diff_us: {summary['methods']['abs_diff_us']:.2f}")
    lines.append("")
    lines.append("7. Sound speed")
    if summary["sound_speed"]["v_m_s"] is None:
        lines.append("   - delta_r not provided, so sound speed was not computed.")
    else:
        lines.append(f"   - delta_r_m: {summary['sound_speed']['delta_r_m']:.6f}")
        lines.append(f"   - v_m_s: {summary['sound_speed']['v_m_s']:.3f}")
        lines.append(f"   - u_v_m_s: {summary['sound_speed']['u_v_m_s']:.3f}")
        lines.append(f"   - U_k2_m_s: {summary['sound_speed']['U_k2_m_s']:.3f}")
        lines.append(f"   - U_m_s: {summary['sound_speed']['U_m_s']:.3f}")
        lines.append(f"   - coverage_factor: {summary['sound_speed']['coverage_factor']:.3f}")
    lines.append("")
    lines.append("8. Uncertainty analysis")
    unc = summary["uncertainty"]
    lines.append(f"   - model: {unc['measurement_model']['equation']}")
    lines.append(f"   - u_tau_us: {unc['combined']['u_tau_us']:.2f}")
    if unc["combined"]["u_v_m_s"] is None:
        lines.append("   - u_v_m_s: not computed")
    else:
        lines.append(f"   - u_v_m_s: {unc['combined']['u_v_m_s']:.3f}")
        lines.append(f"   - expanded_uncertainty_m_s: {unc['combined']['expanded_uncertainty_m_s']:.3f}")
    delta_r = unc["inputs"]["delta_r"]
    if delta_r["estimate"] is None:
        lines.append("   - delta_r uncertainty: not used because delta_r was not provided")
    else:
        lines.append(
            "   - delta_r standard uncertainty: "
            f"{delta_r['standard_uncertainty']:.6f} {delta_r['unit']} ({delta_r['method']})"
        )
    lines.append("   - components:")
    for comp in unc["components"]:
        if comp["active"]:
            lines.append(
                f"     * {comp['name']}: {comp['assessment_type']}, "
                f"u={comp['standard_uncertainty_us']:.2f} us"
            )
    lines.append("")
    lines.append("9. Warnings")
    for warning in summary["warnings"]:
        lines.append(f"   - {warning}")
    lines.append("")
    lines.append("10. Per-chirp overview")
    for row in chirp_rows:
        lines.append(
            f"   - {row['label']}: t={row['expected_time_s']:.3f}s, "
            f"matched={row['matched_tau_us']:.2f} us, gcc={row['gcc_tau_us']:.2f} us, "
            f"xcorr={row['xcorr_tau_us']:.2f} us, "
            f"diff={row['matched_minus_gcc_us']:.2f} us"
        )
    lines.append("")
    lines.append("11. Per-frequency overview")
    for row in freq_rows:
        lines.append(
            f"   - {int(row['frequency_hz'])} Hz: snrL={row['snr_l_db']:.1f} dB, "
            f"snrR={row['snr_r_db']:.1f} dB, wrapped={row['wrapped_phase_rad']:.3f} rad, "
            f"unwrapped={row['unwrapped_phase_rad']:.3f} rad, valid={row['is_valid']}"
        )

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Analyze stereo sound-speed recording with chirp + lock-in phase.")
    parser.add_argument("--audio", required=True)
    parser.add_argument("--manifest", default=None)
    parser.add_argument("--delta-r", type=float, default=None)
    parser.add_argument("--use-sync-calibration", choices=["true", "false", "auto"], default="auto")
    parser.add_argument("--manual-tau0-us", type=str, default="none")
    parser.add_argument("--snr-threshold-db", type=float, default=10.0)
    parser.add_argument("--calibration-position-uncertainty-m", type=float, default=0.01)
    parser.add_argument("--calibration-position-limit-error-m", type=float, default=None)
    parser.add_argument("--calibration-position-confidence-coefficient", type=float, default=3.0)
    parser.add_argument("--delta-r-uncertainty-m", type=float, default=0.005)
    parser.add_argument("--delta-r-limit-error-m", type=float, default=None)
    parser.add_argument("--delta-r-confidence-coefficient", type=float, default=3.0)
    parser.add_argument("--coverage-factor", type=float, default=2.0)
    parser.add_argument("--output-dir", default="analysis_output")
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--anchor", type=float, default=None, help="Manually specify anchor time in seconds (bypasses auto-detection)")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_default_manifest() if args.manifest is None else json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    audio, fs, meta = load_audio(args.audio)
    if meta["channels"] < 2:
        raise RuntimeError("Audio is not stereo")

    left = audio[:, 0].astype(np.float64)
    right = audio[:, 1].astype(np.float64)
    duration_s = len(left) / fs
    audio_quality = compute_audio_quality(audio[:, :2])

    if args.anchor is not None:
        anchor_time_s = args.anchor
        cal_template = make_chirp(fs, 300, 6000, 0.08, -12.0)
        print(f"Using manual anchor: {anchor_time_s:.6f}s")
    else:
        anchor_time_s, cal_template = autodetect_anchor(audio[:, :2], fs, manifest)
    block_template = make_chirp(fs, 500, 5000, 0.08, -12.0)

    cal_rows = []
    for entry in manifest["calibration_chirps"]:
        expected = anchor_time_s + entry["start_time"]
        est = estimate_chirp_delay(left, right, fs, expected, cal_template, 0.08, 0.003)
        cal_rows.append(
            {
                "label": f"cal_{entry['index']}",
                "kind": "calibration",
                "expected_time_s": expected,
                "matched_tau_us": est["matched_tau_s"] * 1e6,
                "gcc_tau_us": est["gcc_tau_s"] * 1e6,
                "xcorr_tau_us": est["xcorr_tau_s"] * 1e6,
                "matched_minus_gcc_us": est["matched_minus_gcc_us"],
                "peak_l": est["peak_l"],
                "peak_r": est["peak_r"],
            }
        )

    cal_taus = np.array([row["matched_tau_us"] for row in cal_rows], dtype=np.float64)
    cal_std_us = float(np.std(cal_taus, ddof=1)) if len(cal_taus) > 1 else 0.0
    cal_median_us = float(np.median(cal_taus))
    cal_quality_pass = bool(len(cal_rows) >= 3 and cal_std_us < 50.0)

    if args.manual_tau0_us.lower() != "none":
        tau0_us = float(args.manual_tau0_us)
        tau0_mode = "manual"
        cal_quality_pass = True
    elif args.use_sync_calibration == "false":
        tau0_us = 0.0
        tau0_mode = "disabled"
    elif args.use_sync_calibration == "true":
        tau0_us = cal_median_us
        tau0_mode = "forced_sync"
    else:
        if cal_quality_pass:
            tau0_us = cal_median_us
            tau0_mode = "auto_sync"
        else:
            tau0_us = 0.0
            tau0_mode = "auto_skip"

    chirp_rows = []
    for block in manifest["blocks"]:
        expected = anchor_time_s + block["chirp_start"]
        est = estimate_chirp_delay(left, right, fs, expected, block_template, 0.08, 0.003)
        chirp_rows.append(
            {
                "label": f"block_{block['index']}_{block['frequency']}",
                "kind": "block",
                "expected_time_s": expected,
                "frequency_hz": block["frequency"],
                "matched_tau_us": est["matched_tau_s"] * 1e6,
                "gcc_tau_us": est["gcc_tau_s"] * 1e6,
                "xcorr_tau_us": est["xcorr_tau_s"] * 1e6,
                "matched_minus_gcc_us": est["matched_minus_gcc_us"],
                "peak_l": est["peak_l"],
                "peak_r": est["peak_r"],
            }
        )

    block_taus_us = np.array([row["matched_tau_us"] for row in chirp_rows], dtype=np.float64)
    block_gcc_us = np.array([row["gcc_tau_us"] for row in chirp_rows], dtype=np.float64)
    block_xcorr_us = np.array([row["xcorr_tau_us"] for row in chirp_rows], dtype=np.float64)
    block_tau_median_us = float(np.median(block_taus_us))
    block_tau_std_us = float(np.std(block_taus_us, ddof=1)) if len(block_taus_us) > 1 else 0.0
    block_gcc_median_us = float(np.median(block_gcc_us))
    block_xcorr_median_us = float(np.median(block_xcorr_us))
    block_xcorr_std_us = float(np.std(block_xcorr_us, ddof=1)) if len(block_xcorr_us) > 1 else 0.0

    if block_xcorr_std_us < block_tau_std_us:
        chirp_primary_method = "xcorr"
        chirp_primary_us = block_xcorr_us
    else:
        chirp_primary_method = "matched"
        chirp_primary_us = block_taus_us
    block_primary_median_us = float(np.median(chirp_primary_us))
    block_primary_std_us = float(np.std(chirp_primary_us, ddof=1)) if len(chirp_primary_us) > 1 else 0.0

    tone_rows = []
    for block in manifest["blocks"]:
        t0 = anchor_time_s + block["analysis_start"]
        t1 = anchor_time_s + block["analysis_end"]
        metrics = estimate_tone_metrics(left, right, fs, block["frequency"], t0, t1)
        tone_rows.append(
            {
                "frequency_hz": block["frequency"],
                "analysis_start_s": t0,
                "analysis_end_s": t1,
                "amplitude_l": metrics["amplitude_l"],
                "amplitude_r": metrics["amplitude_r"],
                "snr_l_db": metrics["snr_l_db"],
                "snr_r_db": metrics["snr_r_db"],
                "wrapped_phase_rad": metrics["wrapped_phase_rad"],
            }
        )

    freqs = np.array([row["frequency_hz"] for row in tone_rows], dtype=np.float64)
    tau_prior_s = block_primary_median_us * 1e-6
    phase_fit = fit_phase_with_prior(freqs, tone_rows, tau_prior_s, args.snr_threshold_db)
    if phase_fit is None:
        raise RuntimeError("Phase fit failed")

    for row, unwrapped, residual, is_valid in zip(
        tone_rows,
        phase_fit["unwrapped_phase_rad"],
        phase_fit["phase_fit_residuals_rad"],
        phase_fit["fit_mask"],
    ):
        row["unwrapped_phase_rad"] = float(unwrapped)
        row["phase_fit_residual_rad"] = float(residual)
        row["is_valid"] = bool(is_valid)
        row["reject_reason"] = "" if is_valid else "phase residual / circular consistency"

    band_unc = estimate_band_uncertainty(
        freqs,
        phase_fit["unwrapped_phase_rad"],
        phase_fit["weights"],
        phase_fit["fit_mask"],
    )

    tau_phase_us = phase_fit["tau_phase_s"] * 1e6
    tau_phase_corr_us = tau_phase_us - tau0_us
    tau_chirp_corr_us = block_primary_median_us - tau0_us
    method_abs_diff_us = abs(tau_phase_corr_us - tau_chirp_corr_us)

    if args.coverage_factor <= 0:
        raise ValueError("coverage factor must be positive")

    delta_r_input = b_type_standard_uncertainty(
        estimate=args.delta_r,
        unit="m",
        standard_uncertainty=args.delta_r_uncertainty_m,
        limit_error=args.delta_r_limit_error_m,
        confidence_coefficient=args.delta_r_confidence_coefficient,
        source="path difference Δr measurement",
    )
    cal_pos_input = b_type_standard_uncertainty(
        estimate=0.0,
        unit="m",
        standard_uncertainty=args.calibration_position_uncertainty_m,
        limit_error=args.calibration_position_limit_error_m,
        confidence_coefficient=args.calibration_position_confidence_coefficient,
        source="sync calibration position uncertainty",
    )

    cal_pos_unc_s = cal_pos_input["standard_uncertainty"] / 343.0
    cal_repeat_unc_s = (cal_std_us * 1e-6) / math.sqrt(max(1, len(cal_rows)))
    tau0_unc_included = False
    tau0_repeat_observed_s = cal_repeat_unc_s if tau0_mode in {"auto_sync", "forced_sync", "manual"} else 0.0
    tau0_position_observed_s = cal_pos_unc_s if tau0_mode in {"auto_sync", "forced_sync", "manual"} else 0.0
    tau0_repeat_component_s = tau0_repeat_observed_s if tau0_unc_included else 0.0
    tau0_position_component_s = tau0_position_observed_s if tau0_unc_included else 0.0
    tau0_unc_observed_s = math.sqrt(tau0_repeat_observed_s ** 2 + tau0_position_observed_s ** 2)
    tau0_unc_s = math.sqrt(tau0_repeat_component_s ** 2 + tau0_position_component_s ** 2)

    tau_fit_unc_s = phase_fit["tau_phase_stderr_s"]
    method_unc_s = method_abs_diff_us * 1e-6 / math.sqrt(3.0)
    method_unc_conservative_s = method_abs_diff_us * 1e-6
    band_unc_s = band_unc["std_s"] if band_unc is not None else 0.0
    tau_total_unc_s = math.sqrt(tau_fit_unc_s ** 2 + tau0_unc_s ** 2 + method_unc_s ** 2 + band_unc_s ** 2)

    tau_s_for_model = abs(tau_phase_corr_us) * 1e-6
    tau_components = [
        make_uncertainty_component(
            "phase_fit",
            "tau",
            "A",
            tau_fit_unc_s,
            "weighted linear fit of phase versus frequency",
        ),
        make_uncertainty_component(
            "frequency_band_subset",
            "tau",
            "A",
            band_unc_s,
            "standard deviation of tau from valid frequency-band subsets",
            active=band_unc is not None,
        ),
        make_uncertainty_component(
            "sync_calibration_repeatability",
            "tau0",
            "A",
            tau0_repeat_observed_s,
            "Bessel standard deviation of calibration chirps divided by sqrt(n); excluded from combined uncertainty by analysis choice",
            active=False,
            note="tau0 may correct tau, but tau0 uncertainty is excluded from u(tau)",
        ),
        make_uncertainty_component(
            "sync_calibration_position",
            "tau0",
            "B",
            tau0_position_observed_s,
            "calibration position standard uncertainty converted to time using 343 m/s; excluded from combined uncertainty by analysis choice",
            active=False,
            note="tau0 may correct tau, but tau0 uncertainty is excluded from u(tau)",
        ),
        make_uncertainty_component(
            "method_consistency",
            "tau",
            "B",
            method_unc_s,
            "chirp/phase discrepancy treated as a rectangular-distribution half-width",
            note="u = abs(tau_phase - tau_chirp) / sqrt(3)",
        ),
    ]

    sound_speed = {
        "delta_r_m": args.delta_r,
        "v_m_s": None,
        "u_v_m_s": None,
        "U_k2_m_s": None,
        "U_m_s": None,
        "coverage_factor": args.coverage_factor,
    }
    sensitivity = None
    relative_uncertainty = None
    if args.delta_r is not None and abs(tau_phase_corr_us) > 1e-9:
        tau_s = tau_s_for_model
        delta_r_abs = abs(args.delta_r)
        v = delta_r_abs / tau_s
        u_delta_r = delta_r_input["standard_uncertainty"]
        rel_u_delta_r = u_delta_r / delta_r_abs if delta_r_abs > 0 else 0.0
        rel_u_tau = tau_total_unc_s / tau_s if tau_s > 0 else 0.0
        rel_u = math.sqrt(rel_u_delta_r ** 2 + rel_u_tau ** 2)
        u_v = v * rel_u
        sensitivity = {
            "dv_d_delta_r_s_inv": 1.0 / tau_s,
            "dv_d_tau_m_s2": -delta_r_abs / (tau_s ** 2),
            "relative_u_delta_r": rel_u_delta_r,
            "relative_u_tau": rel_u_tau,
        }
        relative_uncertainty = rel_u
        sound_speed = {
            "delta_r_m": args.delta_r,
            "v_m_s": v,
            "u_v_m_s": u_v,
            "U_k2_m_s": 2.0 * u_v,
            "U_m_s": args.coverage_factor * u_v,
            "coverage_factor": args.coverage_factor,
        }

    warnings = []
    if audio_quality["pseudo_stereo_risk"]:
        warnings.append("Left/right channels are almost identical; pseudo-stereo risk.")
    if audio_quality["clipping_risk"]:
        warnings.append("Clipping risk detected.")
    if Path(args.audio).suffix.lower() == ".m4a":
        warnings.append("Compressed audio input; result is for feasibility validation only.")
    if tau0_mode == "auto_skip":
        warnings.append("Sync calibration was detected but did not pass quality gate, so tau0 was not used.")
    if method_abs_diff_us > 200.0:
        warnings.append("Chirp and phase results disagree strongly (>200 us).")
    elif method_abs_diff_us > 50.0:
        warnings.append("Chirp and phase results show moderate discrepancy (>50 us).")
    if phase_fit["r2"] < 0.90:
        warnings.append("Phase-frequency fit is weak (R^2 < 0.90).")
    elif phase_fit["r2"] < 0.95:
        warnings.append("Phase-frequency fit is only moderate (R^2 < 0.95).")
    if int(np.sum(phase_fit["fit_mask"])) < 6:
        warnings.append("Fewer than 6 valid frequency points remained after screening.")
    if args.delta_r is None:
        warnings.append("delta_r was not provided, so sound speed was not computed.")
    warnings.append("Recording contains unrelated leading/trailing content; script used chirp pattern to localize the usable segment.")
    warnings.append("Non-lab recording may contain reflections and environmental noise; results should be treated as feasibility-grade.")

    summary = {
        "audio_path": str(Path(args.audio).resolve()),
        "sample_rate_hz": fs,
        "channels": meta["channels"],
        "codec_name": meta["codec_name"],
        "duration_s": duration_s,
        "audio_quality": audio_quality,
        "detected_anchor_time_s": anchor_time_s,
        "calibration": {
            "mode_requested": args.use_sync_calibration,
            "mode_used": tau0_mode,
            "quality_pass": cal_quality_pass,
            "tau0_us": tau0_us,
            "tau0_std_us": cal_std_us,
            "tau0_uncertainty_us": tau0_unc_s * 1e6,
            "tau0_observed_uncertainty_us": tau0_unc_observed_s * 1e6,
            "tau0_uncertainty_included": tau0_unc_included,
        },
        "chirp": {
            "primary_method": chirp_primary_method,
            "block_primary_median_us": block_primary_median_us,
            "block_primary_std_us": block_primary_std_us,
            "block_matched_median_us": block_tau_median_us,
            "block_matched_std_us": block_tau_std_us,
            "block_gcc_median_us": block_gcc_median_us,
            "block_xcorr_median_us": block_xcorr_median_us,
            "block_xcorr_std_us": block_xcorr_std_us,
        },
        "phase": {
            "tau_phase_us": tau_phase_us,
            "tau_phase_corrected_us": tau_phase_corr_us,
            "tau_phase_stderr_us": tau_fit_unc_s * 1e6,
            "r2": phase_fit["r2"],
            "valid_freq_count": int(np.sum(phase_fit["fit_mask"])),
        },
        "methods": {
            "tau_chirp_corrected_us": tau_chirp_corr_us,
            "tau_phase_corrected_us": tau_phase_corr_us,
            "abs_diff_us": method_abs_diff_us,
            "standard_method_uncertainty_us": method_unc_s * 1e6,
            "conservative_method_uncertainty_us": method_unc_conservative_s * 1e6,
        },
        "uncertainty": {
            "tau_fit_uncertainty_us": tau_fit_unc_s * 1e6,
            "tau0_uncertainty_us": tau0_unc_s * 1e6,
            "band_uncertainty_us": band_unc_s * 1e6,
            "tau_total_uncertainty_us": tau_total_unc_s * 1e6,
            "measurement_model": {
                "equation": "v = delta_r / abs(tau); tau = tau_phase - tau0",
                "measurand": "sound_speed",
                "tau_source": "phase.tau_phase_corrected_us",
                "delta_r_source": "sound_speed.delta_r_m",
            },
            "inputs": {
                "delta_r": delta_r_input,
                "tau": {
                    "estimate": tau_s_for_model,
                    "unit": "s",
                    "standard_uncertainty": tau_total_unc_s,
                    "standard_uncertainty_us": tau_total_unc_s * 1e6,
                    "assessment_type": "combined",
                },
                "tau0": {
                    "estimate": tau0_us * 1e-6,
                    "unit": "s",
                    "standard_uncertainty": tau0_unc_s,
                    "standard_uncertainty_us": tau0_unc_s * 1e6,
                    "observed_standard_uncertainty": tau0_unc_observed_s,
                    "observed_standard_uncertainty_us": tau0_unc_observed_s * 1e6,
                    "uncertainty_included": tau0_unc_included,
                    "mode_used": tau0_mode,
                    "quality_pass": cal_quality_pass,
                },
                "calibration_position": cal_pos_input,
            },
            "components": tau_components,
            "combined": {
                "u_tau_s": tau_total_unc_s,
                "u_tau_us": tau_total_unc_s * 1e6,
                "u_v_m_s": sound_speed["u_v_m_s"],
                "expanded_uncertainty_m_s": sound_speed["U_m_s"],
                "coverage_factor": args.coverage_factor,
                "relative_standard_uncertainty": relative_uncertainty,
            },
            "propagation": {
                "rule": "uncorrelated components combined by root-sum-square with sensitivity coefficients",
                "sensitivity_coefficients": sensitivity,
                "delta_r_contribution_m_s": (
                    abs(sensitivity["dv_d_delta_r_s_inv"]) * delta_r_input["standard_uncertainty"]
                    if sensitivity is not None
                    else None
                ),
                "tau_contribution_m_s": (
                    abs(sensitivity["dv_d_tau_m_s2"]) * tau_total_unc_s
                    if sensitivity is not None
                    else None
                ),
            },
            "reporting": {
                "standard_uncertainty_symbol": "uc",
                "expanded_uncertainty_symbol": "U",
                "recommended_format": "v = v_m_s ± U_m_s, k = coverage_factor",
                "notes": [
                    "quality_level and warnings are reliability diagnostics, not uncertainty components.",
                    "Gross mistakes or invalid models should be rejected before uncertainty propagation.",
                ],
            },
        },
        "sound_speed": sound_speed,
        "quality_level": None,
        "warnings": warnings,
    }
    summary["quality_level"] = classify_quality(summary)

    summary_path = out_dir / "summary.json"
    chirp_csv = out_dir / "chirp_delay_results.csv"
    freq_csv = out_dir / "per_frequency_results.csv"
    report_path = out_dir / "analysis_report.txt"

    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    write_csv(
        chirp_csv,
        cal_rows + chirp_rows,
        [
            "label",
            "kind",
            "expected_time_s",
            "frequency_hz",
            "matched_tau_us",
            "gcc_tau_us",
            "xcorr_tau_us",
            "matched_minus_gcc_us",
            "peak_l",
            "peak_r",
        ],
    )
    write_csv(
        freq_csv,
        tone_rows,
        [
            "frequency_hz",
            "analysis_start_s",
            "analysis_end_s",
            "amplitude_l",
            "amplitude_r",
            "snr_l_db",
            "snr_r_db",
            "wrapped_phase_rad",
            "unwrapped_phase_rad",
            "phase_fit_residual_rad",
            "is_valid",
            "reject_reason",
        ],
    )
    write_report(report_path, summary, cal_rows + chirp_rows, tone_rows)

    if args.plot:
        phase_plot = out_dir / "phase_fit.png"
        chirp_plot = out_dir / "chirp_delay_vs_time.png"
        spectrogram_path = out_dir / "spectrogram.png"
        fit_series = [
            {
                "x": [row["frequency_hz"] for row in tone_rows if row["is_valid"]],
                "y": [row["unwrapped_phase_rad"] for row in tone_rows if row["is_valid"]],
                "color": "red",
                "line": False,
            },
            {
                "x": [row["frequency_hz"] for row in tone_rows if not row["is_valid"]],
                "y": [row["unwrapped_phase_rad"] for row in tone_rows if not row["is_valid"]],
                "color": "gray",
                "line": False,
            },
            {
                "x": freqs.tolist(),
                "y": phase_fit["y_hat"].tolist(),
                "color": "blue",
                "line": True,
            },
        ]
        draw_simple_plot(phase_plot, fit_series, "Phase vs Frequency", "Frequency (Hz)", "Phase (rad)")

        chirp_series = [
            {
                "x": [row["expected_time_s"] for row in cal_rows + chirp_rows],
                "y": [row["matched_tau_us"] for row in cal_rows + chirp_rows],
                "color": "darkgreen",
                "line": False,
            },
            {
                "x": [row["expected_time_s"] for row in cal_rows + chirp_rows],
                "y": [row["gcc_tau_us"] for row in cal_rows + chirp_rows],
                "color": "orange",
                "line": False,
            },
            {
                "x": [row["expected_time_s"] for row in cal_rows + chirp_rows],
                "y": [row["xcorr_tau_us"] for row in cal_rows + chirp_rows],
                "color": "purple",
                "line": False,
            },
        ]
        draw_simple_plot(chirp_plot, chirp_series, "Chirp Delay vs Time", "Time (s)", "Delay (us)")
        render_spectrogram(args.audio, spectrogram_path)

    print(f"Analysis complete. Summary: {summary_path}")


if __name__ == "__main__":
    main()
