# 社区插件市场

[索引](index.json) · [清单规范](plugin.schema.json) · [开发指南](../docs/plugins.md)

| 清单 | 状态 | 说明 |
| --- | --- | --- |
| [HA 实体](plugins/ha-entity/plugin.json) | 内置 | 任意域的状态或属性，可添加多个实例 |
| [天气](plugins/weather/plugin.json) | 内置 | 选择 HA weather 实体，自动转换温度 |
| [BTC 美元价](plugins/btc-usd/plugin.json) | 内置 | 直接查询网络报价 |
| [温度示例](plugins/ha-temperature/plugin.json) | 预览 | 在 HA 实体插件中用 IN {value}C 复现 |

当前程序只运行三个已审核的内置插件。第三方可投稿清单，暂不支持一键联网安装。

1. Fork 项目，从最新 pre-release 建分支，复制示例到 plugins/新标识/plugin.json。
2. 按规范修改清单，更新索引和上表。提供输入单位、成功样例、缺失字段样例、来源和授权说明。提交者须有权公开所提交内容。
3. 向 pre-release 提交 PR。维护者核对来源、绑定、数据权限及模拟结果。未集成到运行时的清单保持 preview。

更新时沿用标识并提高版本，下架保留历史。不要在公开讨论中粘贴密钥或实际设备配置。
