# 不确定度分析公式总结

## 1. 测量模型

本实验通过路径差和传播时延差计算空气声速：

$$
v=\frac{\Delta r}{|\tau|}
$$

其中修正后的时延为

$$
\tau=\tau_{\mathrm{phase}}-\tau_0
$$

各量含义：

- $\Delta r$：左右接收端相对声源的路径差；
- $\tau_{\mathrm{phase}}$：由相位-频率线性拟合得到的主时延；
- $\tau_0$：同步校准修正量；
- $\tau$：最终用于计算声速的修正后时延。

## 2. 路径差的不确定度

路径差 $\Delta r$ 使用钢卷尺测量。以 $200\,\mathrm{mm}$ 目标长度为例，重复测量 $n=10$ 次，得到：

$$
\bar{x}=199.99\,\mathrm{mm}
$$

实验标准差为

$$
s(x)=0.120\,\mathrm{mm}
$$

A 类标准不确定度为

$$
u_A(\Delta r)=\frac{s(x)}{\sqrt{n}}
$$

代入数据：

$$
u_A(\Delta r)=\frac{0.120}{\sqrt{10}}=0.038\,\mathrm{mm}\approx0.04\,\mathrm{mm}
$$

钢卷尺最大允差为 $\pm0.8\,\mathrm{mm}$，置信系数取 $C=3$，因此 B 类标准不确定度为

$$
u_B(\Delta r)=\frac{0.8}{3}=0.267\,\mathrm{mm}\approx0.27\,\mathrm{mm}
$$

若 A 类和 B 类不确定度相互独立，则路径差的合成标准不确定度为

$$
u(\Delta r)=\sqrt{u_A^2(\Delta r)+u_B^2(\Delta r)}
$$

代入数据：

$$
u(\Delta r)=\sqrt{0.038^2+0.267^2}\,\mathrm{mm}=0.270\,\mathrm{mm}
$$

因此脚本分析中采用：

$$
u(\Delta r)=0.270\,\mathrm{mm}=0.00027\,\mathrm{m}
$$

## 3. 时延的不确定度

时延的合成标准不确定度由多个分量按平方和开根号合成：

$$
u^2(\tau)=u_{\mathrm{fit}}^2+u_{\mathrm{band}}^2+u_{\mathrm{method}}^2
$$

各分量含义：

- $u_{\mathrm{fit}}$：相位-频率线性拟合标准误差；
- $u_{\mathrm{band}}$：不同频带子集拟合得到的时延离散性；
- $u_{\mathrm{method}}$：chirp 与 phase 方法差异带来的 B 类不确定度。

当前分析中，$\tau_0$ 只作为时延修正量使用，不将同步校准不确定度并入 $u(\tau)$。

其中方法差异项按矩形分布处理：

$$
u_{\mathrm{method}}=\frac{|\tau_{\mathrm{phase}}-\tau_{\mathrm{chirp}}|}{\sqrt{3}}
$$

## 4. 声速不确定度传播

声速测量模型为

$$
v=\frac{\Delta r}{|\tau|}
$$

灵敏系数为

$$
\frac{\partial v}{\partial \Delta r}=\frac{1}{|\tau|}
$$

$$
\frac{\partial v}{\partial \tau}=-\frac{\Delta r}{\tau^2}
$$

在 $\Delta r$ 与 $\tau$ 不相关时，声速的合成标准不确定度可写为

$$
u_c(v)=v\sqrt{\left(\frac{u(\Delta r)}{\Delta r}\right)^2+\left(\frac{u(\tau)}{\tau}\right)^2}
$$

扩展不确定度为

$$
U=k\,u_c(v)
$$

本实验取

$$
k=2
$$

## 5. 247 mm 样本计算过程

### 5.1 基本数据

247 mm 样本的数据为：

$$
\Delta r=0.247\,\mathrm{m}
$$

$$
u(\Delta r)=0.00027\,\mathrm{m}
$$

$$
\tau=0.00071685\,\mathrm{s}
$$

$$
u(\tau)=53.79\,\mu\mathrm{s}=0.00005379\,\mathrm{s}
$$

声速为

$$
v=\frac{0.247}{0.00071685}=344.56\,\mathrm{m/s}
$$

### 5.2 时延不确定度合成

247 mm 样本中各时延不确定度分量为：

$$
u_{\mathrm{fit}}=44.25\,\mu\mathrm{s}
$$

$$
u_{\mathrm{band}}=27.90\,\mu\mathrm{s}
$$

$$
u_{\mathrm{method}}=12.51\,\mu\mathrm{s}
$$

因此

$$
u(\tau)=\sqrt{44.25^2+27.90^2+12.51^2}\,\mu\mathrm{s}
$$

$$
u(\tau)=53.79\,\mu\mathrm{s}
$$

### 5.3 声速合成标准不确定度

路径差相对标准不确定度为

$$
\frac{u(\Delta r)}{\Delta r}=\frac{0.00027}{0.247}=0.00109
$$

时延相对标准不确定度为

$$
\frac{u(\tau)}{\tau}=\frac{0.00005379}{0.00071685}=0.07504
$$

因此声速合成标准不确定度为

$$
u_c(v)=344.56\sqrt{0.00109^2+0.07504^2}
$$

$$
u_c(v)=25.86\,\mathrm{m/s}
$$

扩展不确定度为

$$
U=2u_c(v)=2\times25.86=51.71\,\mathrm{m/s}
$$

## 6. 最终报告结果

247 mm 样本可报告为

$$
v=344.6\pm51.7\,\mathrm{m/s},\quad k=2
$$

按有效数字也可写为

$$
v=(345\pm52)\,\mathrm{m/s},\quad k=2
$$

其中 $51.7\,\mathrm{m/s}$ 是扩展不确定度，不是标准不确定度。

## 7. 结论说明

247 mm 样本中，路径差对声速标准不确定度的贡献约为

$$
0.38\,\mathrm{m/s}
$$

而时延对声速标准不确定度的贡献约为

$$
25.86\,\mathrm{m/s}
$$

因此本实验最终不确定度主要来自时延估计，而不是长度测量。主要限制因素包括相位拟合稳定性、频带选择和 chirp/phase 方法一致性。
