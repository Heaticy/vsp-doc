---
title: 有限差分：步长不是越小越好
subtitle: 数值计算 · 第 3 讲
author: 数值计算课程组
institute: 数学科学学院
date: 2026 秋
profile: beamer
theme: simple
aspectratio: "169"
answer_mode: review
---

# 问题

### 计算机怎样求导？

::: {.objective title="本讲目标"}
理解差分公式的两类误差，并能为给定方法选出合适的步长。
:::

- 导数定义需要取极限 $h\to 0$，计算机只能取有限的 $h$
- 用有限差分代替导数，会引入**截断误差**
- 浮点运算本身有精度上限，还会引入**舍入误差**

### 两个最常用的公式

$$
D_h^{+}f(x)=\frac{f(x+h)-f(x)}{h},\qquad
D_h^{0}f(x)=\frac{f(x+h)-f(x-h)}{2h}
$$

- 前向差分：只用当前点和右侧一点
- 中心差分：用左右对称的两点，计算量相同

# 误差分析

### 截断误差来自 Taylor 展开

$$
f(x\pm h)=f(x)\pm hf'(x)+\frac{h^2}{2}f''(x)\pm\frac{h^3}{6}f'''(x)+\cdots
$$

- 前向差分：$D_h^{+}f-f'=\frac{h}{2}f''+O(h^2)$，一阶
- 中心差分：偶数阶项相消，$D_h^{0}f-f'=\frac{h^2}{6}f'''+O(h^4)$，二阶

### 舍入误差随步长减小而放大

- 双精度机器精度 $\varepsilon\approx 2.2\times 10^{-16}$
- $f(x+h)-f(x)$ 是两个相近数相减，有效位数大量丢失
- 再除以 $h$：舍入误差约为 $\varepsilon|f(x)|/h$

::: {.warning title="结论"}
$h$ 越小，截断误差越小，舍入误差越大。
:::

### 两类误差的平衡点

| 方法 | 总误差近似 | 最优步长 | 最小误差 |
| --- | --- | --- | --- |
| 前向差分 | $\frac{h}{2}\lvert f''\rvert+\frac{\varepsilon\lvert f\rvert}{h}$ | $\sim 10^{-8}$ | $\sim 10^{-8}$ |
| 中心差分 | $\frac{h^2}{6}\lvert f'''\rvert+\frac{\varepsilon\lvert f\rvert}{h}$ | $\sim 10^{-5}$ | $\sim 10^{-11}$ |

### 实验：$\sin x$ 在 $x=1$ 处

![两种差分公式的绝对误差随步长变化](assets/difference-error.png)

### 读图

- 右半段是直线：截断误差主导，斜率分别为 1 和 2
- 左半段呈锯齿：舍入误差主导，两种方法几乎重合
- 拐点就是最优步长，与上一页的估计一致

# 练习与小结

### 课堂练习

:::: {.qa #slide-step kind="open" title="想一想"}
::: {.question}
四阶中心差分的截断误差为 $O(h^4)$，它的最优步长大约是多少？
:::
::: {.answer}
平衡 $h^4$ 与 $\varepsilon/h$，得 $h^\ast\sim\varepsilon^{1/5}\approx 10^{-3}$。
:::
::::

### 小结

::: {.summary title="记住三点"}
- 截断误差随 $h$ 减小而减小，舍入误差随 $h$ 减小而增大
- 阶数为 $p$ 的公式，最优步长约为 $\varepsilon^{1/(p+1)}$
- 选步长前先估计误差，不要直接取机器能表示的最小值
:::
