"""Quick inspection of audio files to understand their structure."""
import numpy as np
import soundfile as sf
from scipy.fft import fft, fftfreq
from pathlib import Path

wav_dir = Path(__file__).parent / "wav"

for wav_file in sorted(wav_dir.glob("*.wav")):
    audio, fs = sf.read(str(wav_file))
    L = audio[:, 0].astype(np.float64)
    R = audio[:, 1].astype(np.float64)
    N = len(L)
    dur = N / fs
    
    print(f"\n{'='*60}")
    print(f"File: {wav_file.name}")
    print(f"  Duration: {dur:.2f}s, Samples: {N}, Fs: {fs} Hz")
    print(f"  L range: [{L.min():.4f}, {L.max():.4f}], RMS: {np.sqrt(np.mean(L**2)):.4f}")
    print(f"  R range: [{R.min():.4f}, {R.max():.4f}], RMS: {np.sqrt(np.mean(R**2)):.4f}")
    print(f"  Cross-corr: {np.corrcoef(L, R)[0,1]:.6f}")
    
    # Spectral analysis in 1-second windows
    print(f"\n  Dominant frequencies per second (top 3):")
    for t_start in range(0, int(dur)):
        idx_s = int(t_start * fs)
        idx_e = min(int((t_start + 1) * fs), N)
        seg = 0.5 * (L[idx_s:idx_e] + R[idx_s:idx_e])
        if len(seg) < 100:
            continue
        window = np.hanning(len(seg))
        spectrum = np.abs(fft(seg * window))[:len(seg)//2]
        freqs = fftfreq(len(seg), 1/fs)[:len(seg)//2]
        
        # Find top 3 peaks
        peaks = []
        work = spectrum.copy()
        for _ in range(3):
            idx = np.argmax(work)
            if spectrum[idx] < 0.01 * spectrum.max():
                break
            peaks.append((freqs[idx], spectrum[idx]))
            lo = max(0, idx - 10)
            hi = min(len(work), idx + 10)
            work[lo:hi] = 0
        
        peak_str = ", ".join([f"{f:.0f}Hz({amp:.3f})" for f, amp in peaks])
        print(f"    {t_start:2d}-{t_start+1:2d}s: {peak_str}")
