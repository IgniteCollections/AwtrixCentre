---
id: AC-05-fix-stock-scroll
workstream: WS-20261228-awtrix2
type: fix
parent: AC-04-implement-stocks
status: completed
created: 2026-12-28
branch: codex/per-762-scroll
baseline: 7767c48
---

# 固定代码，数值横滚

PER-762 的真实屏幕反馈指出，小数抬高和字符粘连导致数字难辨。沿用原绘图通知，左边静止，右边逐列平移等高的完整价格和涨跌幅。报价、市场、配置、调度和其他设备不变。

检查不同长度的代码、不变的左列、右侧相邻帧平移、消息顺序和时长。用 AAPL 比较 AWTRIX 2 下行像素并检查后台预览。保留原有服务，回退时恢复上一版 ticker.py 和 app.js。
