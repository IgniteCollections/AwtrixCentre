# 开发 AwtrixCentre 插件

一个插件是一个 UTF-8 JSON 清单。平台将用户授权的标量按模板格式化并投递给 AWTRIX 2。无需固件、服务器地址、JavaScript 或 Python 依赖。

## 第一个插件

将下列内容存为 plugin.json。在[本机插件市场](http://127.0.0.1:7082/#market)选择「导入清单」，确认后绑定一个以百分数表示的电量实体。例如状态 72.3 会显示 BAT 72%。实体不可用时跳过该项。

```json
{
  "apiVersion": "awtrixcentre/v0.1",
  "id": "demo-battery",
  "version": "0.1.0",
  "name": "设备电量",
  "source": {"provider": "ha.state", "binding": "battery_percent"},
  "refreshSeconds": 120,
  "maxAgeSeconds": 360,
  "display": {"template": "BAT {value}%", "color": "#26C670", "decimals": 0}
}
```

在仓库根目录运行 `python3 marketplace/registry.py /path/to/plugin.json` 可以先做与服务端相同的校验。导入只保存清单，实例由用户另行配置。原始 JSON 文件由开发者保留。不要把令牌、地址、实体名称或其他家庭数据写进插件。

## 契约

以 [JSON Schema](../marketplace/plugin.schema.json) 为结构约束，[registry.py](../marketplace/registry.py) 还检查资源上限和字段关系。只允许声明的字段，禁止脚本、URL、请求头及自定义命令。

| 字段 | 规则 |
| --- | --- |
| apiVersion、id、version | 当前为 awtrixcentre/v0.1，标识以小写字母起始，2 至 32 位小写字母、数字或连字符。版本格式为主.次.修订。 |
| name | 1 至 64 字符，用于管理页，支持中文。 |
| source | ha.state 或 http.json，binding 是本地数据绑定名。 |
| refreshSeconds、maxAgeSeconds | 整数，30 ≤ 刷新秒数 ≤ 有效期 ≤ 86400。读取失败暂停投递，超龄数据不会重新发送。 |
| display | template 为最多 48 个可打印 ASCII 字符，恰有一个 {value}。color 为 #RRGGBB。可选 decimals 为 0 至 6，四舍五入。省略时保留原文。 |

清单序列化后限 4096 字节。单次导入文件限 16 KiB。最多安装 128 个插件，所有插件共用 40 个轮播位置。数据不可用时不能用零代替。模板只做一次文本替换，不执行任何表达式。

### Home Assistant

ha.state 的 binding 描述输入用途。用户为每个实例选择实际实体、状态或属性路径。属性支持嵌套对象和数组，例如 /items/0/title。布尔值转成 ON 和 OFF。非英文文本使用完整值映射。单位由开发者写在模板里，用户应选择相符的输入。内置天气将华氏度转换为摄氏度。点阵按 [HA 天气状态](https://www.home-assistant.io/integrations/weather/) 选择 15 种图标，状态文字保留在后台。未识别的状态用温度计代替，实体不可用时跳过。较长的负温度省略 C，保留度数符号。

### HTTPS JSON

例如将上面示例的 source 换成下列绑定，便可从形如 `{"battery":{"percent":72}}` 的响应提取数据。

```json
{"provider":"http.json","binding":"public_battery","pointer":"/battery/percent"}
```

管理员须在自己的私有 Compose 覆盖文件中配置服务环境变量，再重新创建服务。示例域名是占位符。

```yaml
services:
  centre:
    environment:
      AC_HTTP_SOURCES: '{"public_battery":"https://example.org/status.json"}'
```

只授权可公开展示的无敏感内容的 JSON 文档。获得该绑定的插件可选择文档内的任意标量。仅支持 HTTPS GET，无 HA 授权头，不跟随重定向。请求有超时和响应大小上限。pointer 使用 RFC 6901。未授权的绑定不能安装。内置数字货币由独立适配器读取多个固定报价源，不向第三方共享它的特权。

## 投稿到公共目录

1. 在 [AwtrixCentre-Plugins](https://github.com/IgniteCollections/AwtrixCentre-Plugins) 中从 pre-release 创建分支，新增 plugins/插件标识/plugin.json 并更新 index.json。使用 available 状态。
2. 运行 `python3 registry.py --build`，提交清单、索引和 catalog.json，向 pre-release 发起 PR。说明数据来源、示例、单位和授权。
3. 保持插件 ID 和 source 不变，提升三段数字版本。维护者审核合并至 main 后，用户可以在后台检查更新。图标请向 [AwtrixCentre-Icons](https://github.com/IgniteCollections/AwtrixCentre-Icons) 投稿。

插件只能提供数据转换规则。内置适配器随镜像发布。新版本若修改数据绑定或数据指针，客户端不会提供原位升级。条目下架不影响已有用户的安装快照。插件目录最大 128 条，插件与图标两份目录分别不得超过 512 KiB。

## 股票行情适配器

[stocks 清单](../marketplace/plugins/stocks/plugin.json) 仍使用 awtrixcentre/v0.1 的 http.json、stock_quote 绑定和 /text 指针。服务内置的 [行情适配器](../marketplace/stocks.py) 将市场数据标准化为含 symbol、currency、price、change、asOf、source 和 text 的对象。股票代码列表是用户保存在本地轮播实例上的配置，不包含在公共清单中。

旧版仅刷新目录不能取得新的平台适配器。需更新至 V0.3 及以上并重建容器，保留 settings 卷。安装时只授权固定的 stocks 标识使用该适配器，第三方清单不能自行声明新的联网权限。

## 跨机型显示

同一插件只产生一份带来源、时间的内容。配色属于轮播实例，不能修改共享行情。机型预览与发送目标分开。当前唯一发送目标仍为 AWTRIX 2。AWTRIX 3 离线预览按相同 32×8 布局模拟，股票位图从已有 RGB565 展开到 RGB888。[AWTRIX 3 绘图接口](https://github.com/Blueforcer/awtrix3/blob/main/docs/api.md)使用 RGB888 位图。预览未验证设备字体、定时、亮度或网络协议，不能当作驱动。

## 实体按键与本地音效

用户在轮播实例上设置 middle、sound 和 soundWhen，公共清单不携带这三项。所有插件支持 repeat，股票和数字货币额外支持 next。sound 为 0 或本地音效编号，触发方式 manual 包括立即显示和按键，always 还包括自动轮播。插件只提供内容，不能直接订阅设备、改写按键、上传音频或指定播放网址。

[原版触摸键说明](https://github.com/awtrix/AWTRIX2.0-Docs/blob/master/en-en/touch.md)定义左右切换应用、短按中键交给应用、长按中键进入或退出菜单。AwtrixCentre 在最近一次成功提交的插件上计算导航位置，与 Host 原有应用循环各自独立。控制器需要上报按键。原 Host 仍会同时收到事件，可能先显示原生应用。监听期间收到长按中键会暂停响应短按，再次长按恢复。无法读取 Host 的菜单状态，中途重连可能需要退出菜单再关闭并重新启用监听。建议仅在可信局域网对单控制器启用。

只读 MQTT 客户端使用随机客户端 ID，订阅同一 Host 的 matrixClient。仅接受明确的单键报文，不执行来自消息的任意指令。关屏、过期和 Host 读取失败时不发送通知。长按与保留消息不能直接触发播放。AWTRIX 3 只预览，无实体按键和设备音频连接。

## 内置 HA 实体卡片

ha-entity 的本地实例接受 icon（auto、none 或图标库中的标识）、color（#RRGGBB）、middle（repeat、refresh 或受限的 toggle、turn_on、turn_off）、sound、soundWhen（含 event）、push（off、change、equals、above、below、event）、trigger 与 cooldown（10 至 86400 秒）。公共清单不携带用户的实体、声音或写权限。

使用 HA 的 /api/stream 按事件类型过滤，再按本地实体和属性路径匹配。每张卡最多保留一条待发送事件，超过 60 秒丢弃，配置替换时清空。只在显式中键操作时请求 [HA 服务](https://developers.home-assistant.io/docs/api/rest/)，请求目标由已校验的实体域和动作组成。不会执行事件附带的服务名，也不传入任意附加参数。

## 数字货币行情

保留内置标识 btc-usd，0.2.0 清单使用 crypto_usd 绑定。升级应用后，已安装的旧卡默认只显示 BTC。已卸载的插件不自动重装。新卡实例可配置 symbols、decimals、palette、upColor、downColor 以及 middle。平台负责查价与点阵渲染，第三方清单不能调用这一专用适配器。详见[配置指南](coins.md)。

## V0.5 试用版的 32×8 点阵规范

插件提供数值、显示模板、单位和颜色，AwtrixCentre 在本地排版。清单继续使用 ASCII。温度模板可写 `{value}C` 或 `{value}F`，用数值结尾的 C 和 F 自动配上空心度号。HA 的单位栏也接受 °C、°F、℃ 和 ℉。天气卡将华氏温度换算为摄氏度，普通实体保持源单位。

* 第 0、7 行保持全黑。数字用 4×6，空间不足时使用 3×6。代码字母用 3×6。一般间隔一列，超过六个字符的标识交替使用青白色紧排。
* HA 和天气图标占左侧九列，空一列后显示读数。调整图案只影响发送的副本，保留原图。行情沿用固定标识与横滚数字，百分号跟随涨跌色。
* 常见温度在 22 列内显示。超宽读数先后停留在开头和末尾，避免省略负号和单位。超长文本分段，限制单次通知的帧数。
* 管理页与实机共用帧。增加新显示样式时检查首尾行、负温、小数点、百分号、单位和图标固定位置。
