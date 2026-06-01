import numpy as np
import soundfile as sf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import spectrogram

audio, fs = sf.read("output.wav")
x = audio[:, 0]

f, t, Sxx = spectrogram(x, fs=fs, nperseg=4096, noverlap=3072, scaling="spectrum")

fig, ax = plt.subplots(figsize=(14, 5))
pcm = ax.pcolormesh(t, f, 10 * np.log10(Sxx + 1e-12), shading="gouraud", cmap="inferno")
ax.set_ylim(500, 2500)
ax.set_xlabel("Time / s")
ax.set_ylabel("Frequency / Hz")
ax.set_title("Spectrogram (Left channel, 500-2500 Hz)")
fig.colorbar(pcm, ax=ax, label="Power / dB")
plt.tight_layout()
fig.savefig("spectrogram.png", dpi=150)
print("频谱图已保存为 spectrogram.png")

# 也输出频段能量峰值，帮忙定位每段频率的时间
freqs = [1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700]
print("\n各频段能量峰值位置预览:")
for freq in freqs:
    idx = np.argmin(np.abs(f - freq))
    power = 10 * np.log10(Sxx[idx, :] + 1e-12)
    max_t_idx = np.argmax(power)
    max_t = t[max_t_idx]
    max_power = power[max_t_idx]
    print(f"  {freq} Hz: 峰值时间 {max_t:.2f}s, 功率 {max_power:.1f} dB")
