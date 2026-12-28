---
id: AC-03-implement-market
workstream: WS-20261228-awtrix2
type: implement
status: completed
created: 2026-12-28
branch: codex/per-761-market
baseline: f77eac0
pr: 5
---

# 插件市场

AC-02 的白名单和预览目录已扩展为可安装的声明式目录。保留三项内置适配器及既有实例。空安装表与未迁移状态分开处理，确保卸载后不会恢复默认项。

- 使用 [registry.py](../../../../../marketplace/registry.py) 校验投稿、网络目录和本地导入。安装保存清单快照，刷新只影响可选版本，配置保存在原 settings 卷。
- 使用 [开发指南](../../../../plugins.md) 注册数据绑定。新插件不能提供脚本或任意网址。用户可在现有管理页选取授权实体。
- 运行 python3 -m unittest discover -s tests -v，17 项均通过。覆盖错误格式、重复标识、数据源授权、失败回退和卸载。
- 浏览器按 AC-UI-02 验证湿度插件实际绑定、刷新回读、提交、卸载确认及导入。提交由 Host 确认，未做此次湿度的肉眼验收。测试前后卡片和安装快照相同。
- 回退时恢复服务代码和升级前配置副本。不要移除数据卷。重装会丢弃旧实例，请提前记录自定义配置。
