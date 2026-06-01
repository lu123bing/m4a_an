# Reference 备注文档：TWS 耳机声速测量与相位斜率法

## 1. 报告中的方法定位

本实验的核心不是直接用一次波峰到达时间计算声速，而是在低成本、非理想硬件条件下，用 TWS 耳机获取左右双声道录音，再估计左右接收端之间的传播时延差。主测量方法应强调为“多频稳态正弦的相位斜率法”，chirp 的作用是提供粗时延先验，帮助相位展开和相位锁定，而不是直接决定最终声速。

建议在报告中这样表述：

> 本实验采用 TWS 耳机作为低成本双通道接收端。由于蓝牙耳机与 Android 音频链路存在缓冲、编码、采样率与时钟同步等非理想因素，实验不直接依赖绝对到达时刻，而是估计左右通道之间的相对传播时延。为提高亚采样级时延估计精度，主测量采用多频稳态正弦的相位斜率法，并利用 chirp 粗时延作为相位展开先验，以减少相位跳周和错误支路拟合。

## 2. BibTeX 条目用途说明

### `knapp1976generalized`

用途：支撑普通互相关、广义互相关、GCC-PHAT 这一类时延估计方法。

适合放在：
- chirp 粗时延估计；
- `xcorr` 与 `GCC-PHAT` 方法说明；
- “多种时延估计方法互相验证”的理论背景。

可写入报告：

> 广义互相关方法是经典的双传感器时延估计方法。其基本思想是在频域对互功率谱进行加权，再通过相关函数峰值位置估计两路信号的相对时延。

### `cobos2019frequency`

用途：说明 GCC/TDOA 在混响、噪声、有限带宽条件下会受影响，因此单靠相关峰值不一定稳定。

适合放在：
- 方法局限性；
- 为什么不用 chirp 作为最终结果；
- 为什么需要相位法和质量诊断。

可写入报告：

> 在实际声学环境中，TDOA 估计会受到噪声、混响以及信号带宽的影响，因此本实验没有将单次 chirp 相关峰作为唯一依据，而是将其作为相位展开的先验约束。

### `mathworks_gccphat`

用途：工程实现参考。适合说明 GCC-PHAT 的实际计算流程。

适合放在：
- 程序实现说明；
- 算法流程图；
- 附录中的信号处理方法。

注意：这是文档而不是论文，适合作为工程说明，不建议作为核心理论文献。

### `android_audio_latency`

用途：支撑“Android 音频链路不是理想同步采集系统”。

适合放在：
- TWS/Android 硬件局限；
- 为什么需要双声道有效性检查；
- 为什么开头 chirp 校准不一定可靠。

可写入报告：

> Android 音频链路存在输入延迟、输出延迟和往返延迟，且实际音频路径可能受设备缓冲、采样率与音频时钟影响。因此，本实验将 TWS 耳机视为低成本但非理想的双通道接收设备。

### `android_ble_audio_overview`

用途：说明 Android 13 之后系统层面对 LE Audio 的支持，以及 LE Audio 中 LC3、共享音频、立体声麦克风等特性。

适合放在：
- 实验背景；
- 为什么选择 Android/TWS 耳机作为低成本硬件；
- TWS 设备发展趋势。

可写入报告：

> Android 13 开始提供蓝牙 LE Audio 支持，LE Audio 引入 LC3 编解码器、共享音频、广播音频以及蓝牙麦克风录音能力，为基于消费级耳机的双通道声学实验提供了硬件背景。

### `bluetooth_sig_le_audio_specs`

用途：官方标准入口。用于支撑 LE Audio、LC3、Multi-Stream Audio、Broadcast Audio、Isochronous Channels 等概念。

适合放在：
- 蓝牙音频标准背景；
- TWS 多流同步机制介绍；
- Android BLE Audio 的官方标准来源。

注意：作为标准组织网页，引用权威性较强，但不直接提供实验算法。

### `aosp_leaudio_headtracking`

用途：说明 Android 蓝牙音频中存在低延迟模式、LE Audio 传输机制、空间音频/头部跟踪等与延迟有关的系统设计。

适合放在：
- Android 音频链路复杂性；
- 为什么不同设备和模式下延迟行为不同；
- TWS 不是理想同步双通道采集器。

### `nordic_le_audio`

用途：作为蓝牙 LE Audio、多流音频和低功耗同步传输的工程背景说明。

适合放在：
- TWS 设备背景；
- 多流同步音频简介；
- 低功耗无线音频发展趋势。

注意：这是厂商技术概述，适合做背景材料，不建议作为核心理论依据。

### `pierce2019bluetoothleaudio`

用途：通俗介绍传统 TWS 单流转发可能导致左右耳延迟、卡顿或中断，LE Audio 的多流机制用于改善这类问题。

适合放在：
- 引言；
- 研究动机；
- 消费级 TWS 设备为什么会有同步问题。

注意：这是媒体文章，不建议放在理论方法部分。可以只在引言中轻量引用。

### `synnes2016phase`

用途：支撑“相位斜率可以代表时延”的一般思想。

适合放在：
- 相位斜率法公式说明；
- 多频相位拟合方法；
- 为什么相位随频率的线性斜率可用于估计时延。

注意：该文应用领域是干涉测量/雷达，不是声学声速测量。因此应写成“相位斜率估计思想的参考”，不要写成“本实验方法直接来源”。

## 3. 报告中建议加入的相位法公式

### 3.1 双通道时延模型

设左右通道信号为：

```tex
x_L(t)=s(t)+n_L(t)
```

```tex
x_R(t)=\alpha s(t-\tau)+n_R(t)
```

其中，`tau` 是右通道相对左通道的传播时延差，`alpha` 为左右通道增益差，`n_L(t)` 和 `n_R(t)` 为噪声及混响干扰。

若声源到左右接收端的路径差为：

```tex
\Delta r=r_R-r_L
```

则理想情况下：

```tex
\tau=\frac{\Delta r}{v}
```

因此声速估计为：

```tex
v=\frac{\Delta r}{|\tau|}
```

### 3.2 频域相位差与时延

对频率 `f` 的正弦分量，左右通道复响应为 `L(f)` 和 `R(f)`。定义互谱相位差：

```tex
\phi(f)=\arg\left(R(f)\overline{L(f)}\right)
```

若右通道相对左通道存在时延 `tau`，则：

```tex
R(f)\approx L(f)e^{-j2\pi f\tau}
```

因此：

```tex
\phi(f)\approx -2\pi f\tau + b
```

其中 `b` 表示系统固定相位偏置或通道相位偏置。

由斜率可得：

```tex
\tau=-\frac{1}{2\pi}\frac{d\phi}{df}
```

离散多频点情况下，对 `(f_i, phi_i)` 做线性拟合：

```tex
\phi_i=af_i+b+\epsilon_i
```

则：

```tex
\hat{\tau}_{phase}=-\frac{a}{2\pi}
```

### 3.3 锁相积分提取复响应

在每个正弦 block 的稳定时间窗内，对左右通道分别计算：

```tex
L(f_i)=\sum_{n=n_0}^{n_1} w[n]x_L[n]e^{-j2\pi f_i n/f_s}
```

```tex
R(f_i)=\sum_{n=n_0}^{n_1} w[n]x_R[n]e^{-j2\pi f_i n/f_s}
```

其中，`w[n]` 为 Hann 窗，`f_s` 为采样率。

相位差为：

```tex
\phi_i=\arg\left(R(f_i)\overline{L(f_i)}\right)
```

这一步等价于锁相检测，只保留目标频率附近的信息，因此能抑制宽带噪声和非目标频率干扰。

### 3.4 相位展开与 chirp 先验

实际测得的是包裹相位：

```tex
\phi_i^{wrap}=\operatorname{wrap}(\phi_i)
```

需要选择整数 `k_i` 进行展开：

```tex
\phi_i^{unwrap}=\phi_i^{wrap}+2\pi k_i
```

若盲目展开，噪声或反射可能导致 `k_i` 选择错误。为避免相位跳周，本实验使用 chirp 粗时延作为先验，限制搜索范围：

```tex
\tau\in[\tau_{prior}-\Delta\tau,\ \tau_{prior}+\Delta\tau]
```

并选择使相位残差最小的展开支路：

```tex
\hat{\tau}=\arg\min_{\tau}\sum_i w_i\left[\operatorname{wrap}\left(\phi_i^{wrap}+2\pi f_i\tau-b\right)\right]^2
```

### 3.5 加权线性拟合

若不同频点质量不同，可进行加权最小二乘拟合：

```tex
\min_{a,b}\sum_{i=1}^{N} w_i(\phi_i-af_i-b)^2
```

拟合完成后：

```tex
\hat{\tau}_{phase}=-\frac{\hat{a}}{2\pi}
```

拟合优度可写为：

```tex
R^2=1-\frac{\sum_i w_i(\phi_i-\hat{\phi}_i)^2}{\sum_i w_i(\phi_i-\bar{\phi})^2}
```

### 3.6 声速不确定度传播

最终声速：

```tex
\hat{v}=\frac{\Delta r}{|\hat{\tau}|}
```

若路径差不确定度为 `sigma_Delta_r`，时延不确定度为 `sigma_tau`，则：

```tex
\frac{\sigma_v}{v}\approx \sqrt{\left(\frac{\sigma_{\Delta r}}{\Delta r}\right)^2+\left(\frac{\sigma_\tau}{\tau}\right)^2}
```

即：

```tex
\sigma_v\approx v\sqrt{\left(\frac{\sigma_{\Delta r}}{\Delta r}\right)^2+\left(\frac{\sigma_\tau}{\tau}\right)^2}
```

## 4. 建议的正文引用组合

### 引言/硬件背景

推荐引用：
- `android_ble_audio_overview`
- `bluetooth_sig_le_audio_specs`
- `pierce2019bluetoothleaudio`

写法：

> 随着 TWS 耳机和 LE Audio 的发展，消费级耳机已具备更复杂的无线音频传输、蓝牙麦克风和多流音频能力。但这类设备仍然包含编码、缓冲、蓝牙链路调度和设备内部同步机制，因此不能简单等同于实验室双通道同步采集系统。

### 方法理论

推荐引用：
- `knapp1976generalized`
- `cobos2019frequency`
- `synnes2016phase`

写法：

> 粗时延估计采用互相关和广义互相关思想；主时延估计采用多频相位斜率法。由于相位随频率的线性斜率与时延对应，可以通过多频点加权拟合获得亚采样级时延估计。

### 工程实现与局限性

推荐引用：
- `android_audio_latency`
- `aosp_leaudio_headtracking`
- `mathworks_gccphat`

写法：

> Android 音频路径存在输入/输出延迟、缓冲和设备时钟等因素；蓝牙音频还涉及不同传输模式和低延迟策略。因此，本实验通过双声道有效性检查、chirp 粗时延、相位展开约束和多方法交叉验证来降低非理想硬件带来的影响。

## 5. 使用建议

1. 核心理论文献优先使用 `knapp1976generalized`、`cobos2019frequency` 和 `synnes2016phase`。
2. Android/TWS 背景优先使用官方文档：`android_audio_latency`、`android_ble_audio_overview`、`bluetooth_sig_le_audio_specs`。
3. `Wired` 和 `Nordic` 更适合放在引言或背景，不适合作为核心算法依据。
4. 报告中不要把 TWS 耳机描述成“高精度同步采集系统”，更准确的说法是“低成本、非理想但可通过算法约束利用的双声道接收端”。
5. 相位法部分应强调：chirp 提供粗时延先验，相位斜率法给出最终精测结果。
