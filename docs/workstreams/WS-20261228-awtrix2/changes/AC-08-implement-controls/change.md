---
id: AC-08-implement-controls
workstream: WS-20261228-awtrix2
type: implement
parent: AC-03-implement-market
status: completed
created: 2026-12-28
branch: codex/per-765-controls
baseline: c769d6c
ticket: PER-765
---

# 插件按键和提示音

沿用原 Host，MQTT 只订阅控制器上报。实体键和页面按键共用已启用卡片的导航，手动触发走原电源和有效期检查。声音编号属于用户实例，默认静音，导入插件不能自动绑定音效。AWTRIX 3 不联网。

检查按键短按、菜单、消息过滤、播放条件、编号、存档、无效音频、浏览器上传和设备只读订阅。若需回退，先关闭实体键，恢复基线脚本和静态目录，保留设置卷与上传文件。
