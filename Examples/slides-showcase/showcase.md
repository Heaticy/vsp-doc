---
title: 低成本 PM2.5 传感器的现场校准
subtitle: 一周对比实验与线性校准模型
author:
  - 陈思远
  - 林晓
institute: 环境数据实验室
date: 2026 年 10 月
profile: beamer
theme: simple
answer_mode: review
closing: 谢谢 · 欢迎讨论
---

# 研究背景

### 为什么要校准

- 低成本传感器价格约为参考站设备的 1/100，适合高密度布点。
- 但光散射原理对**湿度**和**颗粒物成分**敏感，读数系统性偏高。
- 未经校准的数据会把“传感器偏差”误读为“局地污染”。

::: {.objective title="本次汇报的目标"}
说明一种只需一周共址数据的校准流程，并给出误差可降低多少的证据。
:::

### 已有做法的局限

::: {.note title="共址校准"}
把传感器与参考站并排放置一段时间，用参考值拟合校准关系，再部署到现场。
:::

::: {.warning title="常见误区"}
只用出厂系数或单点比例换算，会在高湿天气下把误差放大 30% 以上。
:::

# 方法

### 校准模型

以参考站浓度 $y$ 为目标，用原始读数 $x$ 与相对湿度 $h$ 建立线性模型：

$$\hat{y} = \beta_0 + \beta_1 x + \beta_2 \frac{h^2}{1-h},\qquad \mathrm{RMSE}=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(\hat{y}_i-y_i)^2}$$

::: {.tip title="为什么用 h²/(1−h)"}
它近似描述颗粒物吸湿增长：湿度越接近饱和，修正项增长越快。
:::

### 实现

```python
import numpy as np

def fit(raw, humidity, reference):
    growth = humidity**2 / (1 - humidity)
    X = np.column_stack([np.ones_like(raw), raw, growth])
    beta, *_ = np.linalg.lstsq(X, reference, rcond=None)
    return beta  # [β0, β1, β2]
```

### 实验设置

| 项目 | 设置 | 说明 |
| --- | --- | --- |
| 传感器 | 6 台同型号 | 随机选自同一批次 |
| 共址时长 | 7 天 | 每 2 小时取平均 |
| 训练 / 验证 | 前 5 天 / 后 2 天 | 按时间切分，避免泄漏 |
| 评价指标 | RMSE、R² | 与参考站逐点比较 |

# 结果与讨论

### 一周对比

![校准前后与参考站的 PM2.5 对比（示意数据）](pm25-week.pdf){width=92%}

### 结论

::: {.summary title="要点"}
- 校准后 RMSE 由 18.6 降至 3.1 µg/m³，R² 由 0.71 升至 0.95。
- 湿度修正项贡献了约三分之一的误差下降。
- 一周共址数据足以得到稳定的系数。
:::

### 课堂思考

:::: {.qa #humidity kind="open"}
::: {.question}
部署地比共址点更潮湿时，误差会怎样变化？
:::
::: {.hint}
想一想修正项在 $h \to 1$ 时的行为。
:::
::: {.answer}
湿度超出训练范围，模型外推使误差增大；应在潮湿季节补充共址数据。
:::
::::

### 下一步

::: {.task title="接下来两周"}
- 在雨季重复共址实验，检验系数的季节稳定性。
- 为每台设备记录漂移，评估是否需要每月复校。
:::
