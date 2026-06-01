"""锁相法双声道相位分析 —— 提取 TDoA (时间差)"""
import numpy as np
import soundfile as sf
from scipy.fft import fft, fftfreq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ── 加载数据 ──
audio, fs = sf.read("output.wav")
L = audio[:, 0].astype(np.float64)
R = audio[:, 1].astype(np.float64)
total_samples = len(L)
total_time = total_samples / fs

print(f"采样率: {fs} Hz, 总时长: {total_time:.2f}s")
print()

# ── 频率段定义 ──
freqs_target = [1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700]

# 每段 [start_s, end_s]，基于频谱图峰值位置的 ±3s 安全窗口
segments_s = [
    (3.5, 8.0),    # 1000 Hz
    (11.5, 15.5),  # 1100 Hz
    (18.5, 23.0),  # 1200 Hz
    (26.0, 30.5),  # 1300 Hz
    (33.5, 40.0),  # 1400 Hz
    (43.0, 46.0),  # 1500 Hz
    (48.0, 53.0),  # 1600 Hz
    (56.0, 62.0),  # 1700 Hz
]

# ── 锁相提取 ──
phase_diffs = []

for i, (freq, (t_start, t_end)) in enumerate(zip(freqs_target, segments_s)):
    idx_start = int(t_start * fs)
    idx_end = int(t_end * fs)
    idx_start = max(0, idx_start)
    idx_end = min(total_samples, idx_end)

    seg_L = L[idx_start:idx_end]
    seg_R = R[idx_start:idx_end]
    N = len(seg_L)

    fft_L = fft(seg_L)
    fft_R = fft(seg_R)
    fft_freqs = fftfreq(N, 1 / fs)

    idx_f = np.argmin(np.abs(fft_freqs - freq))
    A_L = fft_L[idx_f]
    A_R = fft_R[idx_f]

    phi = np.angle(A_R * np.conj(A_L))
    phase_diffs.append(phi)
    print(f"  {freq:4d} Hz | 段 {t_start:.1f}-{t_end:.1f}s ({N}样本) | φ = {phi:+.4f} rad")

print()

# ── 相位展开 ──
phi_unwrapped = [phase_diffs[0]]
for i in range(1, len(phase_diffs)):
    delta = phase_diffs[i] - phase_diffs[i - 1]
    delta = (delta + np.pi) % (2 * np.pi) - np.pi
    phi_unwrapped.append(phi_unwrapped[-1] + delta)

phase_diffs_unwrapped = np.array(phi_unwrapped)
freqs = np.array(freqs_target, dtype=np.float64)

print("展开后相位:")
for f, p in zip(freqs, phase_diffs_unwrapped):
    print(f"  {f:.0f} Hz: {p:+.4f} rad")

# ── 线性拟合 ──
coeffs = np.polyfit(freqs, phase_diffs_unwrapped, 1)
a, b = coeffs
print(f"\n拟合: φ(f) = a·f + b")
print(f"  a = {a:.6e} rad/Hz")
print(f"  b = {b:.4f} rad")

tau = -a / (2 * np.pi)
print(f"\n⏱  时间差 τ = {tau*1e6:.2f} µs = {tau*1e3:.4f} ms")

phi_fit = a * freqs + b
ss_res = np.sum((phase_diffs_unwrapped - phi_fit) ** 2)
ss_tot = np.sum((phase_diffs_unwrapped - np.mean(phase_diffs_unwrapped)) ** 2)
r2 = 1 - ss_res / ss_tot
print(f"  R² = {r2:.6f}")

v_sound = 343
dist_diff = abs(tau) * v_sound
print(f"\n  若声速 = {v_sound} m/s, 距离差 Δr = {dist_diff*100:.2f} cm")
print(f"  (音源到右耳比左耳{'近' if tau > 0 else '远'} |τ|)")
print()

# ── 画图 ──
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

ax1.scatter(freqs, phase_diffs_unwrapped, c="red", s=40, zorder=3, label="measured")
ax1.plot(freqs, phi_fit, "b--", linewidth=1.5, label=f"linear fit (R²={r2:.4f})")
ax1.set_xlabel("Frequency / Hz")
ax1.set_ylabel("Phase difference φ / rad")
ax1.set_title("Phase vs Frequency (unwrapped)")
ax1.legend()
ax1.grid(True, alpha=0.3)

residuals = phase_diffs_unwrapped - phi_fit
ax2.bar(freqs, residuals, width=20, color="steelblue", alpha=0.7)
ax2.axhline(0, color="black", linewidth=0.5)
ax2.set_xlabel("Frequency / Hz")
ax2.set_ylabel("Residual / rad")
ax2.set_title("Fit Residuals")
ax2.grid(True, alpha=0.3)

plt.tight_layout()
fig.savefig("phase_analysis.png", dpi=150)
print("图表已保存为 phase_analysis.png")

# ── 可信度判断 ──
print("\n── 可信度判断 ──")
if r2 > 0.95:
    print("✅ R² > 0.95 — 相位-频率线性关系很好")
elif r2 > 0.85:
    print("⚠️ R² > 0.85 — 可接受但有偏差")
else:
    print("❌ R² < 0.85 — 相位-频率不是线性关系，数据不可靠")

tau_ms = tau * 1e3
if 0.5 < abs(tau_ms) < 5.0:
    print(f"✅ |τ| = {abs(tau_ms):.2f} ms 在合理范围 (0.5-5 ms)")
elif abs(tau_ms) < 0.1:
    print("⚠️ |τ| 太小，可能是声源在正中或左右声道混叠")
else:
    print(f"⚠️ |τ| = {abs(tau_ms):.2f} ms 超出典型范围，需验证物理位置")
