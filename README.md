# Sound Speed Measurement Analysis Tool

A Python toolkit for measuring the speed of sound using a two-channel (stereo) acoustic recording. The experiment uses a chirp + lock-in phase technique to extract the time delay between two microphones separated by a known path difference, then computes sound speed and its uncertainty.

## Principle

A stereo audio file contains two channels recorded from two microphones at different distances from a sound source. The path difference $\Delta r$ is known from physical measurement. The acoustic time delay $\tau$ is estimated using two independent methods:

1. **Chirp matched-filter** — cross-correlation of a known chirp signal between channels
2. **Lock-in phase** — linear fit of unwrapped phase vs. frequency across multiple pure tones

The sound speed is then:

$$v = \frac{\Delta r}{|\tau|}$$

## Quick Start

```bash
# Install dependencies
pip install numpy

# Analyze a recording (basic)
python analyze_sound_speed.py \
  --audio recording.wav \
  --delta-r 0.198 \
  --output-dir results/

# With plots
python analyze_sound_speed.py \
  --audio recording.wav \
  --delta-r 0.247 \
  --delta-r-uncertainty-m 0.00027 \
  --output-dir results/ \
  --plot
```

## Scripts

| Script | Description |
|--------|-------------|
| `analyze_sound_speed.py` | **Core analysis script.** Reads a stereo audio file, detects calibration chirps, estimates chirp delays and phase delays, computes sound speed with full uncertainty analysis. |
| `generate_signal.py` | Generates a test WAV file with the expected signal structure (calibration chirps + tone blocks). |
| `make_precise_spectrogram.py` | Generates high-resolution spectrograms for visual inspection. |
| `phase_analysis.py` | Standalone phase analysis with FFT-based lock-in detection. |
| `plot_spectrogram.py` | Simple spectrogram plotter. |
| `check_stereo.py` | Utility to inspect stereo channel properties of an audio file. |

## Signal Structure

The expected recording format (matching `generate_signal.py` output):

```
0.0 – 1.0 s    Silence
1.0 – 2.3 s    5× calibration chirps (300→6000 Hz, 80 ms, 300 ms spacing)
2.3 – 10.3 s   Gap (for moving the speaker to measurement position)
10.3 – 32.4 s  14 test blocks:
                 each: 80 ms chirp (500→5000 Hz)
                       + 150 ms guard tone (500 Hz, -40 dBFS)
                       + 1.2 s pure tone (1000-2300 Hz in 100 Hz steps)
                       + 150 ms guard tone
32.4 – 33.4 s  Silence
```

## Command-Line Arguments

### Required
- `--audio PATH` — Input audio file (WAV, M4A, or any ffmpeg-supported format)

### Measurement
- `--delta-r FLOAT` — Path difference $\Delta r$ in meters (e.g. `0.198` for 198 mm)
- `--delta-r-uncertainty-m FLOAT` — Standard uncertainty of $\Delta r$ (default: `0.005` m)
- `--delta-r-limit-error-m FLOAT` — B-type limit error for $\Delta r$
- `--delta-r-confidence-coefficient FLOAT` — Confidence coefficient for $\Delta r$ limit error (default: `3.0`)

### Calibration
- `--use-sync-calibration {true,false,auto}` — Calibration mode (default: `auto`)
- `--manual-tau0-us FLOAT` — Manually specify $\tau_0$ in µs (bypasses auto-calibration)
- `--calibration-position-uncertainty-m FLOAT` — Position uncertainty of calibration setup (default: `0.01` m)

### Analysis
- `--snr-threshold-db FLOAT` — SNR threshold for valid frequency points (default: `10.0`)
- `--anchor FLOAT` — Manually specify anchor time in seconds (bypasses chirp auto-detection)
- `--manifest PATH` — Custom JSON manifest for signal timing (uses built-in defaults if omitted)

### Output
- `--output-dir PATH` — Output directory (default: `analysis_output`)
- `--plot` — Generate phase-fit and chirp-delay plots
- `--coverage-factor FLOAT` — Coverage factor $k$ for expanded uncertainty (default: `2.0`)

## Output Files

Each analysis produces:

| File | Description |
|------|-------------|
| `summary.json` | Complete analysis results: sound speed, uncertainties, quality metrics, all intermediate values |
| `chirp_delay_results.csv` | Per-chirp delay estimates (matched filter, GCC-PHAT, cross-correlation) |
| `per_frequency_results.csv` | Per-frequency phase measurements, SNR, validity flags |
| `analysis_report.txt` | Human-readable text report |
| `phase_fit.png` | Phase vs. frequency plot (with `--plot`) |
| `chirp_delay_vs_time.png` | Chirp delay over time (with `--plot`) |
| `spectrogram.png` | Audio spectrogram (with `--plot`) |

## Uncertainty Model

The measurement model is:

$$v = \frac{\Delta r}{|\tau|}, \quad \tau = \tau_{\text{phase}} - \tau_0$$

Combined standard uncertainty:

$$u_c(v) = v \sqrt{\left(\frac{u(\Delta r)}{\Delta r}\right)^2 + \left(\frac{u(\tau)}{\tau}\right)^2}$$

where $u(\tau)$ includes:

| Component | Type | Description |
|-----------|------|-------------|
| `phase_fit` | A | Standard error from weighted linear fit of phase vs. frequency |
| `frequency_band_subset` | A | Std. dev. of $\tau$ from leave-one-out and band-split subsets |
| `sync_calibration_repeatability` | A | Bessel std. of calibration chirps / $\sqrt{n}$ |
| `sync_calibration_position` | B | Position uncertainty converted to time via 343 m/s |
| `method_consistency` | B | $|\tau_{\text{phase}} - \tau_{\text{chirp}}| / \sqrt{3}$ |

Expanded uncertainty: $U = k \cdot u_c(v)$, typically $k = 2$.

## Example

```bash
# Analyze a 198mm well recording with calibration
python analyze_sound_speed.py \
  --audio recording.wav \
  --delta-r 0.198 \
  --delta-r-uncertainty-m 0.00027 \
  --use-sync-calibration auto \
  --output-dir analysis_198mm/ \
  --plot

# Check results
cat analysis_198mm/analysis_report.txt
```

## Requirements

- Python >= 3.12
- NumPy
- Pillow (for plot generation)
- FFmpeg / FFprobe (for non-WAV audio formats)
