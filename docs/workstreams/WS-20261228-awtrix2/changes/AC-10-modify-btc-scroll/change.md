---
id: AC-10-modify-btc-scroll
workstream: WS-20261228-awtrix2
type: modify
parent: AC-02-implement-v01
related_changes: [AC-05-fix-stock-scroll, AC-07-modify-weather-icons]
status: completed
created: 2026-12-28
branch: codex/per-760-btc-scroll
baseline: 4d677ad
ticket: PER-760
---

# 比特币标记固定与数值横滚

沿用股票数字和天气位图通知。BTC 美元报价显示为固定比特币标记和横向移动的数字，保留后台文字模板、小数精度、数据源、缓存和声音配置。只修改 BTC 原有卡片，不需要重新安装插件。

核对整帧标记位置、数字逐列移动、超宽价格和小数、终帧完整性以及通知结束命令。检查实机下行与浏览器正常、减少动态效果两种模式。回退可恢复基线的四个运行文件，不涉及数据迁移。
