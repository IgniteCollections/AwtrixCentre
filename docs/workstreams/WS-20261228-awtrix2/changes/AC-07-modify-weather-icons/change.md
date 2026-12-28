---
id: AC-07-modify-weather-icons
workstream: WS-20261228-awtrix2
type: modify
parent: AC-02-implement-v01
status: completed
created: 2026-12-28
branch: codex/per-760-weather-icons
baseline: 05476d3
---

# 天气图标

PER-760 根据实机反馈将天气文字滚动替换为一张静态位图。保留原 HA 数据、摄氏换算、插件配置和列表说明。按 [HA 天气状态](https://www.home-assistant.io/integrations/weather/) 绘制图标。当前只下发 AWTRIX 2，AWTRIX 3 仅离线预览。

检查 15 种图标、温度范围、不可用状态和通知命令，核对浏览器画面与控制器下行。回退可恢复基线的服务端和管理页，无需修改配置。
