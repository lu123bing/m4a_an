"""生成双声道测试音频 — TWS 声速实验用 (v2: 每block内嵌chirp)

结构:
  0.0-1.0s      静音
  1.0-2.3s      5x 校准chirp (300->6000Hz, 80ms, 间隔300ms)
  2.3-10.3s     操作空档 (500Hz -40dBFS, 8s)
  10.3-32.4s    正式测试 (14 blocks)
                  每block: 80ms chirp(500->5000Hz)
                          + 150ms 低电平500Hz
                          + 1.2s 正弦波(50ms淡入淡出)
                          + 150ms 低电平500Hz
  32.4-33.4s    结束静音
"""

import numpy as np
import soundfile as sf
from pathlib import Path

FS = 48000
MAIN_DBFS = -12.0
PILOT_DBFS = -40.0
CHIRP_DBFS = -12.0


def db2lin(db):
    return 10 ** (db / 20)


def make_tone(freq, duration, dbfs):
    t = np.arange(int(duration * FS)) / FS
    return db2lin(dbfs) * np.sin(2 * np.pi * freq * t)


def apply_fade(sig, fade_in_s, fade_out_s):
    out = sig.copy()
    n_in = int(fade_in_s * FS)
    n_out = int(fade_out_s * FS)
    if n_in > 0:
        w = 0.5 * (1 - np.cos(np.pi * np.arange(n_in) / n_in))
        out[:n_in] *= w
    if n_out > 0:
        w = 0.5 * (1 + np.cos(np.pi * np.arange(n_out) / n_out))
        out[-n_out:] *= w
    return out


def make_chirp(f_start, f_end, duration, dbfs):
    t = np.arange(int(duration * FS)) / FS
    amp = db2lin(dbfs)
    phase = 2 * np.pi * (f_start * t + 0.5 * (f_end - f_start) * t**2 / duration)
    sig = amp * np.sin(phase)
    return apply_fade(sig, 0.005, 0.005)


# 预生成
silence_1s = np.zeros(int(1.0 * FS))
pilot_150ms = make_tone(500, 0.150, PILOT_DBFS)
pilot_8s = make_tone(500, 8.0, PILOT_DBFS)
cal_chirp = make_chirp(300, 6000, 0.080, CHIRP_DBFS)
block_chirp = make_chirp(500, 5000, 0.080, CHIRP_DBFS)

# 构建
segments = []

# 1. 静音
segments.append(silence_1s)

# 2. 校准 chirp x5
cal_gap = np.zeros(int(0.300 * FS) - len(cal_chirp))
for i in range(5):
    segments.append(cal_chirp)
    if i < 4:
        segments.append(cal_gap)

# 3. 操作空档
segments.append(pilot_8s)

# 4. 正式测试
freqs = list(range(1000, 2400, 100))
for freq in freqs:
    segments.append(block_chirp)
    segments.append(pilot_150ms)
    tone = apply_fade(make_tone(freq, 1.20, MAIN_DBFS), 0.05, 0.05)
    segments.append(tone)
    segments.append(pilot_150ms)

# 5. 结束静音
segments.append(silence_1s)

# 保存
mono = np.concatenate(segments)
stereo = np.column_stack([mono, mono])

total_dur = len(mono) / FS
print(f"总时长: {total_dur:.2f}s, 样本数: {len(mono)}")

out_path = Path("test_signal.wav")
sf.write(str(out_path), stereo, FS, subtype="PCM_16")
print(f"已保存: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

# 时间表
print("\n── 时间表 ──")
t = 1.0 + 5 * 0.080 + 4 * 0.220
print(f"  0.0 -  1.0s  静音")
print(f"  1.0 - {t:.1f}s  5x校准chirp (300->6000Hz)")
t0 = t + 8.0
print(f"  {t:.1f} - {t0:.1f}s  操作空档 (500Hz -40dBFS)")
print(f"  {t0:.1f}s        正式测试开始")

block_dur = 0.080 + 0.150 + 1.200 + 0.150
for i, freq in enumerate(freqs):
    start = t0 + i * block_dur
    c_end = start + 0.080
    s_start = start + 0.230
    s_end = s_start + 1.200
    print(f"  {freq:4d} Hz: chirp {start:.2f}-{c_end:.2f} | "
          f"正弦 {s_start:.2f}-{s_end:.2f} | "
          f"分析 {s_start+0.25:.2f}-{s_start+0.95:.2f}")

t_end = t0 + 14 * block_dur
print(f"  {t_end:.1f}s        结束静音")
print(f"  {t_end+1.0:.1f}s        文件结束")
