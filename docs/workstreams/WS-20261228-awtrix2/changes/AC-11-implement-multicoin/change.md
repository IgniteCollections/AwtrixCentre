---
id: AC-11-implement-multicoin
workstream: WS-20261228-awtrix2
type: implement
parent: AC-10-modify-btc-scroll
related_changes: [AC-06-modify-stock-palette, AC-08-implement-controls]
status: completed
created: 2026-12-28
branch: codex/per-767-crypto
baseline: 963826a
ticket: PER-767
---

# 数字货币自选列表

保留 btc-usd 标识和现有卡片，缺省为 BTC。按股票交互方式配置币种、精度、涨跌颜色和中键。行情必须是同一来源的美元现货与过去 24 小时变化。按代码独立缓存、同名股票与币种隔离。保留 HA、天气、股票和声音。

验证旧卡、代码、异常跳过、取数失败、轮播、停用、符号和图标不动、服务确认后推进游标以及移动端。样例币种仅用于隔离验收。回退可恢复基线程序与部署前的设置备份，保留用户音效。
