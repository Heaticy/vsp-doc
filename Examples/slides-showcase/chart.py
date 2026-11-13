"""Regenerate pm25-week.pdf from synthetic illustrative data: python3 chart.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

CJK_FONTS = [Path.home() / ".local/share/fonts/MiSans/MiSans-Regular.ttf",
             Path("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf")]
cjk = next(path for path in CJK_FONTS if path.exists())
font_manager.fontManager.addfont(str(cjk))

plt.rcParams.update({"font.family": [font_manager.FontProperties(fname=cjk).get_name()], "font.size": 11,
                     "pdf.fonttype": 42,
                     "axes.spines.top": False, "axes.spines.right": False})
rng = np.random.default_rng(7)
hours = np.arange(0, 24 * 7, 2)
reference = 34 + 14 * np.sin(hours / 24 * 2 * np.pi - 1.2) + 6 * np.sin(hours / 61) + rng.normal(0, 2, hours.size)
raw = reference * 1.32 + 6 + rng.normal(0, 4.5, hours.size)
calibrated = reference + rng.normal(0, 2.4, hours.size)

fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
ax.plot(hours, raw, color="#C9A27E", lw=1.3, label="原始读数")
ax.plot(hours, calibrated, color="#2F6F8F", lw=1.8, label="校准后")
ax.plot(hours, reference, color="#333333", lw=1.0, ls="--", label="参考站")
ax.set_xticks(range(0, 24 * 7 + 1, 24), [f"第{d}天" for d in range(1, 9)])
ax.set_ylabel("PM2.5 / (µg·m⁻³)")
ax.grid(axis="y", color="#E3E3E3", lw=0.6)
ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(0, 1.0))
fig.tight_layout()
fig.savefig("pm25-week.pdf", facecolor="white")
