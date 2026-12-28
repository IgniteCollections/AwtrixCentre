# AwtrixCentre 插件市场

[打开本机市场](http://127.0.0.1:7082/#market) · [开发与投稿](../docs/plugins.md) · [Schema](plugin.schema.json)

## 在后台使用

1. 搜索插件，或点「可安装」查看新条目。点「安装」确认版本、数据源和模板。安装只保存清单。
2. 选择实体或属性，检查单位和小数位，保存到轮播。关闭弹窗不会卸载插件，稍后可点「配置」完成绑定。
3. 需要多条卡片时点「新增」。配置打开第一项，编辑其他项可从轮播列表点对应名称。
4. 从轮播页删除卡片只移除一个实例。市场「卸载」会列出全部关联实例，确认后删除这些配置和插件快照。设备已经接收的消息仍会播完。
5. 「检查更新」读取[独立插件仓库](https://github.com/IgniteCollections/AwtrixCentre-Plugins)的公开目录。可升级的插件有版本按钮，点击即可保留配置升级。失败时继续使用本地目录。请勿卸载重装来更新。

## 随附目录

| 插件 | 数据源 | 默认显示 |
| --- | --- | --- |
| [股票行情](plugins/stocks/plugin.json) | [美股、澳股和 A 股自选列表](../docs/stocks.md) | AAPL 102.50 +2.50% |
| [室内湿度](plugins/ha-humidity/plugin.json) | HA 相对湿度，百分数 | RH 48% |
| [家庭用电](plugins/ha-power/plugin.json) | HA 瞬时功率，瓦 | PWR 835W |
| [HA 室内温度](plugins/ha-temperature/plugin.json) | HA 摄氏度 | IN 22.1C |
| [HomeAssistant助手](plugins/ha-entity/plugin.json) | 任意授权实体状态或属性 | 自定义 |
| [天气](plugins/weather/plugin.json) | HA weather 实体 | SUNNY 25.0C |
| [比特币美元价格](plugins/btc-usd/plugin.json) | 内置报价源 | BTC $62001 |

最后三项默认安装，允许卸载。示例数值仅演示格式。请为功率插件选择单位为 W 的实体，kW 输入不会自动换算。其他开发者提供的 JSON 文件可直接通过「导入清单」安装。卸载本地导入插件后，再次安装需要原始文件。
