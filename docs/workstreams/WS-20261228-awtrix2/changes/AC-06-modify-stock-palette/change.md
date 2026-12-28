---
id: AC-06-modify-stock-palette
workstream: WS-20261228-awtrix2
type: modify
parent: AC-05-fix-stock-scroll
status: completed
created: 2026-12-28
branch: codex/per-762-palette
baseline: 67c7963
---

# 股票配色、报价有效性和机型预览

PER-762 延伸到两种机型的预览和股票配置。保留同一个行情缓存，按卡片和市场生成颜色，不对 AWTRIX 3 发送请求。价格、涨跌幅继续使用同一条报价。

验收覆盖三市场、多卡配色、无效输入、长假和未来时间，检查浏览器保存与刷新、离线模式禁止发送。回退可恢复上述基线的服务代码和静态资源，原配置仍可读。
