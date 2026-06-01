import numpy as np
import soundfile as sf

audio, fs = sf.read("output.wav")
print(f"采样率: {fs} Hz")
print(f"数组形状: {audio.shape}")
print(f"数据类型: {audio.dtype}")

if audio.ndim == 1:
    print("⚠️ 这是单声道，不能做双麦时间差分析。")
else:
    L = audio[:, 0].astype(np.float64)
    R = audio[:, 1].astype(np.float64)

    corr = np.corrcoef(L, R)[0, 1]
    print(f"\n左右声道相关系数: {corr:.8f}")

    diff = np.max(np.abs(L - R))
    print(f"左右声道最大差异: {diff:.2f}")

    rms_L = np.sqrt(np.mean(L ** 2))
    rms_R = np.sqrt(np.mean(R ** 2))
    print(f"左声道 RMS: {rms_L:.4f}")
    print(f"右声道 RMS: {rms_R:.4f}")
    print(f"RMS 比值 L/R: {rms_L / rms_R:.4f}")

    if corr > 0.999 and diff < 10:
        print("\n⚠️ 警告：左右声道几乎完全一样，可能是伪双声道。")
    else:
        print("\n✅ 左右声道存在明显差异，可以继续分析。")
