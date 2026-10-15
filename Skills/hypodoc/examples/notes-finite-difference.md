---
title: 有限差分与步长选择
subtitle: 数值计算 · 第 3 讲笔记
author: 数值计算课程组
date: 2026 秋
profile: article
theme: course-notes
answer_mode: review
abstract: 用 Taylor 展开推导前向差分与中心差分的截断误差，再结合浮点舍入误差解释为什么步长不能无限缩小。
---

# 从导数定义到差分公式

导数定义为 $f'(x)=\lim_{h\to 0}[f(x+h)-f(x)]/h$。计算机无法取极限，只能取一个有限的步长 $h$，于是得到**前向差分**

$$
D_h^{+}f(x)=\frac{f(x+h)-f(x)}{h}.
$$

对足够光滑的 $f$，Taylor 展开给出

$$
f(x+h)=f(x)+hf'(x)+\frac{h^2}{2}f''(\xi),\qquad \xi\in(x,x+h),
$$

代入后得到 $D_h^{+}f(x)-f'(x)=\frac{h}{2}f''(\xi)$，截断误差为 $O(h)$。

把 $x+h$ 与 $x-h$ 两处的展开相减，一阶项以外的偶数阶项互相抵消，得到**中心差分**

$$
D_h^{0}f(x)=\frac{f(x+h)-f(x-h)}{2h},\qquad D_h^{0}f(x)-f'(x)=\frac{h^2}{6}f'''(\eta).
$$

::: {.table #tab-methods kind="comparison" caption="两种差分公式的比较"}
| 方法 | 需要的函数值 | 截断误差 | 最优步长量级 |
| --- | --- | --- | --- |
| 前向差分 | $f(x)$、$f(x+h)$ | $O(h)$ | $\sqrt{\varepsilon}\approx 10^{-8}$ |
| 中心差分 | $f(x-h)$、$f(x+h)$ | $O(h^2)$ | $\sqrt[3]{\varepsilon}\approx 10^{-5}$ |
:::

# 舍入误差决定步长下限

双精度浮点数的机器精度约为 $\varepsilon\approx 2.2\times10^{-16}$。分子 $f(x+h)-f(x)$ 是两个相近数之差，相对误差会被放大；除以 $h$ 后，舍入误差约为 $\varepsilon|f(x)|/h$。总误差因此近似为

$$
E(h)\approx \frac{h}{2}|f''(x)|+\frac{\varepsilon|f(x)|}{h},
$$

在 $h^\ast\sim\sqrt{\varepsilon}$ 处取最小。比较表的最后一列就来自这一估计；中心差分同理可得 $h^\ast\sim\sqrt[3]{\varepsilon}$。

::: {.figure #fig-error src="assets/difference-error.png" caption="sin x 在 x = 1 处两种差分公式的绝对误差" width="0.82"}
:::

误差曲线的右侧是截断误差主导的直线段，斜率分别为 1 和 2；左侧是舍入误差主导的锯齿段。两段交汇处就是最优步长：前向差分约在 $h=10^{-8}$ 处达到 $10^{-9}$ 量级，中心差分约在 $h=10^{-5}$ 处达到 $10^{-12}$ 量级。

::: {.warning title="常见误区"}
步长越小并不意味着越准确。$h$ 小于最优步长之后，误差反而随 $h$ 减小而增大。
:::

在 Python 中可以直接复现上图的数据：

```python
import numpy as np

h = np.logspace(-15, -1, 120)
forward = (np.sin(1 + h) - np.sin(1)) / h
central = (np.sin(1 + h) - np.sin(1 - h)) / (2 * h)
error = np.abs(central - np.cos(1))
print(h[error.argmin()])  # 约 1e-5
```

::: {.summary title="本讲要点"}
- 截断误差来自 Taylor 展开的截断，随 $h$ 减小而减小。
- 舍入误差来自浮点相减，随 $h$ 减小而增大。
- 中心差分的阶更高，最优步长更大，可达到的最小误差也更小。
:::

# 课后练习

:::: {.qa #ex-order kind="open" title="练习 1"}
::: {.question}
取 $f(x)=x^2$，写出 $D_h^{+}f(x)$ 与 $D_h^{0}f(x)$ 的表达式，并分别计算它们与 $f'(x)$ 的差。
:::
::: {.hint}
展开 $(x\pm h)^2$ 后再化简。
:::
::: {.answer}
$D_h^{+}f(x)=2x+h$，误差为 $h$；$D_h^{0}f(x)=2x$，误差为 $0$。
:::
::: {.solution}
对二次多项式 $f'''\equiv 0$，中心差分的截断误差项 $\frac{h^2}{6}f'''(\eta)$ 恒为零，所以结果精确；前向差分的误差项 $\frac{h}{2}f''=h$ 不为零。
:::
::::

:::: {.qa #ex-step kind="single-choice" title="练习 2"}
::: {.question}
在双精度下用中心差分估计导数，下列哪个步长最接近最优？
:::
::::: {.choices}
::: {.choice #step-16}
$10^{-16}$
:::
::: {.choice #step-8}
$10^{-8}$
:::
::: {.choice #step-5}
$10^{-5}$
:::
::: {.choice #step-1}
$10^{-1}$
:::
:::::
::: {.answer choices="step-5"}
中心差分的总误差约为 $\frac{h^2}{6}|f'''|+\frac{\varepsilon|f|}{h}$，在 $h\sim\sqrt[3]{\varepsilon}\approx 6\times10^{-6}$ 处最小。
:::
::::
