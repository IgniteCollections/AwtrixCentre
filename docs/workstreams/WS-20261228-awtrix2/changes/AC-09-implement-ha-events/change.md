---
id: AC-09-implement-ha-events
workstream: WS-20261228-awtrix2
type: implement
parent: AC-08-implement-controls
status: completed
created: 2026-12-28
branch: codex/per-766-ha
baseline: 6182de3
ticket: PER-766
---

# HA 实体和事件提醒

给内置 ha-entity 每个实例独立配置图标、文字颜色、中键、声音、推送规则和冷却时间。共用一个 HA SSE 订阅并保留轮询，队列按实例合并，不将事件载荷交给插件。服务调用限定在用户显式选择的实体上。验证阶段使用隔离灯具替身，真实 HA 只读，真实屏幕只用 AWTRIX 2。

按浏览器路径检查保存、重载和窄屏。验证状态边沿、同名事件、不可用值、冷却、断开后轮询和服务调用范围。回退前禁用写入动作、推送并恢复原有卡片，保留设置卷与音效。
