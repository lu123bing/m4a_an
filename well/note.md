**lab**:
室温: 26
- 112
- 161
- 176
- 195(失败样例)
- 249

**lib**
室温:25
- 198

**宿舍**
室温:26
- 247

## 如何看 `summary.json`

先看 `quality_level` 和 `warnings`，但不要只看这两个字段。`quality_level` 是脚本的工程筛选结果，不是严格计量学结论；真正判断可靠性要同时看相位拟合、chirp/phase 自洽性、录音质量和按 PDF 定义得到的不确定度。

核心字段：

- `sound_speed.v_m_s`：最终声速结果。若为 `null`，说明运行时没有给 `delta_r`，只能看时延，不能引用声速。
- `sound_speed.u_v_m_s`：声速的合成标准不确定度，约等于 1 倍标准不确定度。
- `sound_speed.U_k2_m_s`：扩展不确定度，脚本按 `k=2` 计算，即 `U = 2 u_v`。正式表述优先用这个：`v = ... ± U m/s, k=2`。
- `phase.tau_phase_corrected_us`：相位法修正后的主时延。声速主要由它算出。
- `methods.tau_chirp_corrected_us`：chirp 粗时延修正值，用来交叉验证相位法。
- `methods.abs_diff_us`：相位法和 chirp 法的差值，是可靠性最关键的字段之一。小于 `50 us` 较好，`50-150 us` 是中等差异，大于 `200 us` 基本不可信。
- `phase.r2`：相位-频率线性拟合质量。大于 `0.98` 较好，`0.95-0.98` 可作为中等质量，小于 `0.90` 要谨慎或剔除。
- `phase.valid_freq_count`：进入拟合的有效频点数。至少要有 8 个左右才比较稳；少于 6 个脚本会告警。
- `chirp.block_primary_std_us`：chirp 各块时延的离散程度。越小越稳定；大于几十微秒时说明环境反射、定位或通道状态可能不稳。
- `calibration.mode_used` / `calibration.quality_pass`：是否使用了同步校准 `tau0`。`auto_skip` 表示检测到校准段但质量不过关，所以没有使用；`forced_sync` 表示强制使用，若 `quality_pass=false` 要特别小心。
- `audio_quality.clipping_risk`：削顶风险。为 `true` 时结果仍可参考，但不能作为高质量数据。
- `audio_quality.pseudo_stereo_risk`：伪立体声风险。为 `true` 时左右通道几乎相同，时延测量基本不可靠。

注意：`warnings`、`quality_level`、`r2`、`valid_freq_count`、`abs_diff_us` 首先是可靠性诊断量。它们用于判断本次测量模型是否成立，不能直接等同于“不确定度”。若模型明显不成立，应剔除或重测，而不是只把不确定度写大。

判断顺序：

1. 先排除 `warnings` 中的硬伤：伪立体声、强削顶、`R^2 < 0.90`、方法差异大于 `200 us`。
2. 再看 `methods.abs_diff_us`。chirp 与 phase 自洽，比单独的 `r2` 更重要；`r2` 高但 `abs_diff_us` 很大，仍不可信。
3. 再看 `sound_speed.u_v_m_s` 或 `U_k2_m_s` 相对 `v_m_s` 的比例。若 `U_k2 / v` 已经达到几十个百分点，说明只能作趋势或失败样例，不适合作为最终结果。
4. 最后结合室温判断物理合理性。25-26 摄氏度空气声速约在 `346-347 m/s` 附近，结果明显偏离且不确定度很大时，不应强行解释。

## `well/` 当前结果简读

| 样本 | `quality_level` | `r2` | 有效频点 | `abs_diff_us` | `u_tau_us` | `v_m_s` | `U_k2_m_s` | 判断 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 112 mm | low | 0.894 | 9 | 193.67 | 127.03 | 351.46 | 280.22 | 拟合弱、方法差异接近 200 us，扩展不确定度过大，只能参考。 |
| 161 mm | low | 0.941 | 13 | 1.22 | 39.05 | 349.12 | 59.14 | chirp/phase 很一致，但 `r2 < 0.95`，可作为辅助样本，不宜单独作为最终最好结果。 |
| 176 mm | medium | 0.967 | 14 | 34.10 | 40.65 | 342.90 | 54.32 | 自洽性较好，但有削顶风险；可用，报告时必须保留扩展不确定度。 |
| 195 mm | low | 0.614 | 9 | 2.88 | 62.19 | 3693.66 | 8701.60 | 失败样例。强制校准质量不过关且声速物理上不合理，应剔除。 |
| 198 mm | low | 0.977 | 8 | 400.94 | 236.69 | 348.83 | 290.92 | 声速数值看似合理，但 chirp/phase 差异超过 400 us，模型不自洽，不作为有效测量。 |
| 247 mm | medium | 0.972 | 9 | 21.67 | 53.79 | 344.56 | 51.71 | 自洽性好，校准通过，结果接近室温声速；可作为较好的数据之一。 |
| 249 mm | medium | 0.978 | 12 | 78.23 | 64.22 | 339.12 | 59.33 | 中等方法差异，结果偏低但仍在扩展不确定度内；可作辅助数据。 |

最适合引用的结果优先级：`247 mm`、`176 mm`、`249 mm`；`161 mm` 可作为补充自洽样本；`112 mm` 谨慎；`195 mm` 和 `198 mm` 不作为有效测量。

## 严格按 PDF 做不确定度分析

PDF 的顺序是：建立测量模型，评定每个输入量的标准不确定度，按灵敏系数合成，必要时给扩展不确定度。不要把“不确定度”和“误差”混用：误差是真值偏差，通常未知；不确定度是表征合理赋予被测量之值分散性的参数。

### 1. 测量模型

本实验的被测量是空气声速 `v`。根据 `总结.md`，脚本使用的物理模型是

```text
v = Δr / |τ|
τ = τ_phase - τ0
```

其中 `Δr` 是左右接收端相对于声源的路径差，不是声源到耳机的绝对距离，也不能简单把文件名中的长度当作无不确定度的真值。`τ` 是相位法得到并经过 `tau0` 修正后的传播时延差。

### 2. 输入量和标准不确定度

按 PDF，标准不确定度分 A 类和 B 类。

A 类评定：基于观测列统计分析。若有观测列 `x1, x2, ..., xn`，先用 Bessel 公式求实验标准差

```text
s(x) = sqrt( sum((xi - xbar)^2) / (n - 1) )
```

平均值的 A 类标准不确定度为

```text
uA(xbar) = s(x) / sqrt(n)
```

对应到本实验：

- `phase.tau_phase_stderr_us` / `uncertainty.tau_fit_uncertainty_us`：相位-频率加权线性拟合给出的时延标准不确定度，可作为 `τ` 的 A 类分量。
- `uncertainty.band_uncertainty_us`：用不同频带子集重复拟合得到的时延离散度，可作为频点选择和反射影响下的 A 类稳定性分量。
- 若有多次独立录音，应对多次得到的 `v` 或 `τ` 再做 A 类评定：`uA(vbar)=s(v)/sqrt(n)`。这是目前 `summary.json` 没有覆盖的整次重复性不确定度。

B 类评定：基于非重复观测信息，例如仪器允差、经验、技术说明、几何读数限度。PDF 给出的形式是

```text
uB = Δ仪 / C
```

其中 `Δ仪` 是最大允差或极限误差，`C` 是按分布或置信水平确定的置信系数。对应到本实验：

- `u(Δr)`：路径差测量的不确定度，来自尺子分度、摆位、声源/耳机中心位置判断。若用尺子读数，应先按 PDF 的仪器误差规则确定 `Δ仪`，再除以 `C` 得到标准不确定度。当前 `well/` 结果已按下文的长度测量合成标准不确定度重跑，即 `--delta-r-uncertainty-m 0.00027`，并写入 `uncertainty.inputs.delta_r`；若有新的极限误差记录，可改用 `--delta-r-limit-error-m` 和 `--delta-r-confidence-coefficient` 重跑。
- `τ0`：同步校准只作为时延修正量使用；当前分析按要求不把同步校准不确定度并入 `u(τ)`。脚本仍在 `uncertainty.inputs.tau0.observed_standard_uncertainty_us` 中记录其观测不确定度，但 `uncertainty_included=false`。
- `methods.standard_method_uncertainty_us`：脚本把 `chirp` 与 `phase` 的差异视为一个区间型方法分量，并按 `abs_diff_us / sqrt(3)` 转为标准不确定度。这属于 B 类评定，因为它不是同一量的严格重复观测，而是基于不同方法差异对模型偏差的估计。报告中必须说明这个分布假设。

### 3. 合成标准不确定度

PDF 的合成规则是：若各分量不相关，则

```text
uc(y)^2 = sum( (∂f/∂xi)^2 * u(xi)^2 )
```

脚本先合成时延标准不确定度：

```text
u(τ)^2 =
  u_fit(τ)^2
  + u_band(τ)^2
  + u_method(τ)^2
```

对应字段是：

```text
uncertainty.tau_total_uncertainty_us = u(τ)
```

它是“时延合成标准不确定度”，不是扩展不确定度。

再由 `v = Δr / |τ|` 传播到声速。灵敏系数为

```text
∂v/∂Δr = 1 / |τ|
∂v/∂τ = -Δr / τ^2
```

因此可写成相对形式：

```text
uc(v) = v * sqrt( (u(Δr)/Δr)^2 + (u(τ)/τ)^2 )
```

对应字段是：

```text
sound_speed.u_v_m_s = uc(v)
```

### 4. 扩展不确定度和结果报告

PDF 中扩展不确定度为

```text
U = k * uc(y)
```

脚本给出的

```text
sound_speed.U_k2_m_s = 2 * sound_speed.u_v_m_s
```

即取 `k=2` 的扩展不确定度。正式结果应写成：

```text
v = 344.6 ± 51.7 m/s, k = 2
```

这里 `344.6` 来自 `sound_speed.v_m_s`，`51.7` 来自 `sound_speed.U_k2_m_s`。按 PDF 的有效数字规则，不确定度通常保留 1-2 位有效数字，测量结果末位与不确定度末位对齐。

### 5. 可靠性判断不能替代不确定度

严格按 PDF，不确定度评定的前提是测量模型成立，且粗大错误已经剔除。本实验中以下情况应先判为模型或数据质量问题：

- `audio_quality.pseudo_stereo_risk=true`：左右声道不是有效独立测量，不能进入不确定度合成。
- `phase.r2 < 0.90`：相位-频率线性模型弱，`τ` 的估计不可靠。
- `methods.abs_diff_us > 200 us`：chirp 与 phase 明显不自洽，可能发生相位跳周、反射锁峰或几何定义错误。
- `forced_sync` 且 `calibration.quality_pass=false`：强制使用了质量不过关的 `τ0`，不能当作可靠修正。
- `v_m_s` 物理上明显不合理，例如 `195 mm` 的 `3693.66 m/s`，这是失败样例，不应靠扩大 `U` 来保留。

这些判断属于剔除粗大误差和检验模型有效性，不是把所有异常都塞进 `uc`。

### 6. 需要补充或修改

- `analyze_sound_speed.py` 已经补充结构化 `uncertainty` 字段，包含 `measurement_model`、`inputs`、`components`、`combined`、`propagation` 和 `reporting`。
- `summary.json` 已记录 `delta_r`、`tau`、`tau0`、`calibration_position` 等输入量，并标明 A 类或 B 类评定。
- `summary.json` 保留旧字段 `tau_total_uncertainty_us`，同时在 `uncertainty.combined.u_tau_us` 中明确它是“时延合成标准不确定度”。
- 脚本已支持 PDF 的 B 类写法：若有极限误差，可用 `--delta-r-limit-error-m ... --delta-r-confidence-coefficient ...` 或 `--calibration-position-limit-error-m ... --calibration-position-confidence-coefficient ...`，脚本会按 `uB = Δ / C` 转成标准不确定度。
- 报告最终结果时不要只写 `quality_level`，应写 `v ± U, k=2`，并说明 `U` 来自 `sound_speed.U_k2_m_s`。
- 若要更严格，需要增加多次独立录音的 A 类评定，把整次实验重复性的 `s(v)/sqrt(n)` 与单次脚本不确定度合成。
- `methods.standard_method_uncertainty_us = abs_diff_us / sqrt(3)` 的分布假设要在报告中说明；若不接受该假设，则 `abs_diff_us` 只能作为一致性诊断，不能作为标准不确定度分量。

当前数据够做“单次录音 + 路径差 B 类输入 + 时延拟合 A 类分量”的完整传播分析；不够做更严格的“多次独立重复录音 A 类评定”。

## 路径差测量的不确定度补充

这里补充的是 `Δr` 的长度测量不确定度。若把路径差测量近似看作一次长度测量，则它属于声速模型

```text
v = Δr / |τ|
```

中的输入量 `Δr`，应先得到 `u(Δr)`，再通过灵敏系数传递到 `u(v)`。

以 **200 mm** 目标长度为例，使用 1 m 量程钢卷尺重复测量 10 次：

| 次数 | 测量值 / mm |
| -- | -------: |
| 1  |    199.9 |
| 2  |    200.1 |
| 3  |    200.0 |
| 4  |    199.8 |
| 5  |    200.2 |
| 6  |    200.0 |
| 7  |    199.9 |
| 8  |    200.1 |
| 9  |    200.0 |
| 10 |    199.9 |

平均值为

```text
xbar = 199.99 mm
```

按 PDF 的 Bessel 公式

```text
s(x) = sqrt( sum((xi - xbar)^2) / (n - 1) )
```

这组数据的实验标准差为

```text
s(x) = 0.120 mm
```

A 类标准不确定度为

```text
uA(L) = s(x) / sqrt(n)
      = 0.120 / sqrt(10)
      = 0.038 mm
      ≈ 0.04 mm
```

钢卷尺的 B 类不确定度来自仪器最大允差。PDF 中 1 m / 1 mm 钢卷尺最大允差为 `±0.8 mm`，钢卷尺置信系数取 `C = 3`，所以

```text
uB(L) = 0.8 / 3
      = 0.267 mm
      ≈ 0.27 mm
```

若认为 A 类重复读数和 B 类仪器允差彼此独立，则长度测量的合成标准不确定度为

```text
uc(L) = sqrt( uA(L)^2 + uB(L)^2 )
      = sqrt(0.038^2 + 0.267^2)
      = 0.270 mm
      ≈ 0.27 mm
```

因此，对约 200 mm 的路径差测量，报告和脚本中建议采用

```text
u(Δr) = 0.27 mm = 0.00027 m
```

注意：`uA(L) ≈ 0.04 mm` 只反映重复读数离散性；最终用于 `Δr` 的标准不确定度应使用合成后的 `uc(L) ≈ 0.27 mm`。由于 B 类仪器允差远大于 A 类重复性，本例中长度不确定度主要由钢卷尺允差决定。

若要让脚本严格使用这个长度不确定度，应重跑时传入：

```bash
--delta-r-uncertainty-m 0.00027
```

也可以按 PDF 的极限误差写法传入：

```bash
--delta-r-limit-error-m 0.0008 --delta-r-confidence-coefficient 3
```

但第二种写法只包含钢卷尺 B 类分量，不包含上面的 A 类重复测量分量。若要同时包含 A 类和 B 类，先手算 `uc(L)=0.00027 m`，再用 `--delta-r-uncertainty-m 0.00027` 更直接。
