# AWTRIX 2 接口与控制器协议

[实机记录](workstreams/WS-20261228-awtrix2/changes/AC-01-investigate-host/change.md) · [插件开发](plugins.md)

首版建议保留原 Java Host。让 AwtrixCentre 将插件数据转换成 Host 的临时应用。这样可以沿用时钟轮播，避免同时有两个服务控制同一块屏幕。

## 两层协议

| 路径 | 传输与载荷 | 用途 |
| --- | --- | --- |
| AwtrixCentre → Host | TCP 7000，HTTP POST，JSON | 状态查询、临时应用、通知 |
| 外部应用 ↔ Host | 用户另配的 MQTT broker，默认前缀 awtrix | 可选应用接口，未确认本机启用 |
| Host ↔ 控制器 | 控制器主动连 TCP 7001，源码使用 MQTT | 下行二进制绘图，上行事件和状态 |

端口为本次部署值。HTTP 路径中的 v3 是 **AWTRIX 2 的 API 版本**。不要把外部 MQTT 的 JSON 发给控制器，也不要把设备端口当管理页。仅在可信局域网内访问。

## Host 接口

依据[上游 API 文档固定版本](https://github.com/awtrix/AWTRIX2.0-Docs/blob/21dbdf5cb0c357dcc831cb21d93f771f041916cb/en-en/api.md)。在本机设置 AWTRIX_HOST 为带协议和管理端口的内网地址。只读查询示例如下。

```sh
curl --fail --max-time 5 -H 'Content-Type: application/json' \
  --data '{"get":"powerState"}' "${AWTRIX_HOST}/api/v3/basics"
```

| 路径（省略 /api/v3） | 行为与驱动约束 |
| --- | --- |
| /basics | 只允许指定 get 字段。该路径也接受控制指令，禁止透传插件请求。matrixInfo 可能包含局域网地址和 Wi-Fi 名称，只保留必要字段。 |
| /temporaryapp | 常规卡片使用稳定 name 和正整数 lifetime。同名重发更新，按轮播调用次数递减。用 {"remove":"名称"} 撤回本应用。 |
| /notify | 一次性消息。force 为 false 时排队。duration 按秒，repeat 优先。对超时请求不要盲目重发。 |
| /draw | 图形先写缓冲，show 才显示。非重复模式需 exit 恢复轮播。Host 2045 调用该路由出现 setdraw 参数错误，禁止在该版本使用。 |

外部 MQTT 对应 awtrix/basics、awtrix/temporaryapp、awtrix/notify、awtrix/draw。查询响应默认在 awtrix/response，前缀可变。未验证本机 broker 与权限设置。

### 从插件到显示的一次转换

下例是拟发送给 /temporaryapp 的模拟请求，尚未写入实机。

```json
{"name":"ac-ha-temperature","lifetime":1,"text":"IN 21.4C","color":[86,207,255]}
```

驱动保留 ac- 前缀，按实例分配唯一名称。先核对已有 AppLoop，避免同名覆盖。刷新周期、缓存有效期按秒，轮播寿命按次数，不能直接换算。停用或超龄时撤回；Host 离线时无法保证立即撤下，故默认只保留一轮，恢复连接后先清理再刷新。HTTP 成功只能证明 Host 响应，验收还要确认屏幕显示和时钟恢复。

## 控制器源码分析

依据 [0.43 参考源码](https://github.com/IgniteCollections/AWTRIX2.0-Controller/blob/360a21bcf0430ff39a9520841e4b81cf68bf1ec8/src/AWTRIXController.cpp#L1146-L1164) 和 [PubSubClient 默认值](https://github.com/IgniteCollections/AWTRIX2.0-Controller/blob/360a21bcf0430ff39a9520841e4b81cf68bf1ec8/lib/PubSubClient/src/PubSubClient.h#L18-L32)。以下为源码行为，未对实机抓包，也未确认所烧录二进制与该提交一致。

1. Wi-Fi 客户端使用配置中的 Host 和端口。库默认 MQTT 3.1.1、保活 15 秒、包缓冲 3000 字节。不能将缓冲大小当作可用图像长度。
2. 客户端 ID 含随机后缀。连接后订阅 awtrixmatrix/#，向 matrixClient 发布 connected。固定主题不提供设备隔离，不能仅凭随机 ID 推断下行路由。
3. MQTT 回调直接将载荷交给 updateMatrix。上行包含纯文本或 JSON，例如 type 为 MatrixInfo。USB 路径另有长度前缀，Wi-Fi 不应添加该前缀。
4. 源码中超过 20 秒未更新会重置连接状态标记。该计时与 MQTT 保活分开。未来替代 Host 前，需要验证空闲、断线和重新订阅行为。

### 绘制帧

[命令分派](https://github.com/IgniteCollections/AWTRIX2.0-Controller/blob/360a21bcf0430ff39a9520841e4b81cf68bf1ec8/src/AWTRIXController.cpp#L712-L928)读取首字节作为操作码。下表操作码为十进制，坐标为大端 16 位，RGB 每通道一字节。

| 操作码 | 后续字节 | 含义 |
| --- | --- | --- |
| 0 | x, y, RGB, 文本 | 光标偏移 (+1,+5)，字符经过 utf8ascii 转换，不保证支持中文 |
| 1 | x, y, 单字节宽高, 逐行大端 16 位像素 | 位图，载荷总长 7 + 2 × 宽 × 高，32×8 为 519 字节 |
| 4 | x, y, RGB | 画单点 |
| 8 | 无 | 刷新显示 |
| 9 | 无 | 清空缓冲 |
| 12 | 无 | 请求 MatrixInfo，返回版本和传感器等信息 |

离线测试向量（十六进制，每行独立载荷）如下。示例只用于检查编码器，不应直接推送到正在运行的屏幕。

```text
09
04 00 01 00 02 FF 80 00
08
```

预期清屏、在 (1,2) 写入橙色、刷新。后续实现应拒绝错误长度、越界坐标、未知命令和不符合尺寸的位图。参考代码存在多种 32×8 接线布局，无法单凭源码判断实际走线。若需要中文，应先离线验证点阵渲染，再考察 Host 绘图与轮播恢复。


## 2045 版股票翻页实机记录

直接调用 /api/v3/draw 返回 200 却导致 Java Host 停止响应，重启原服务后恢复。股票使用 /api/v3/notify 的 drawing 布尔选项，将含 draw 列表的对象序列化为 data 字符串。每组包含五张 32×8 RGB565 位图，各自执行 show、wait，组末执行 exit。不要在异常时改用旧版 /draw。

实机观察到五个长度为 519 字节的下行位图载荷，逐像素匹配后均有刷新命令。普通通知保持原有接口。浏览器预览使用同一帧序列，系统开启减少动态效果时直接切换首尾两页。

## 2045 版股票横滚

AC-05 替换了上面的五帧翻页。仍使用一次绘图通知，帧数按字符宽度动态计算。AAPL 验证样例共 46 帧，逐帧匹配到发往控制器的位图和刷新命令。左 16 列固定，右侧从价格滚动到涨跌幅。后台使用相同的数据，开启减少动态效果时只切换各个停顿位置。

## 只显示时钟时

先在运行日志中查看「屏幕状态读取失败」「电源状态读取失败」和「轮播下发未确认」。Host 2045 即使返回 HTTP 200，正文也可能为空。此时控制器的原生时钟仍能运行。用上面的只读查询确认返回的是包含 powerState 的 JSON。不要把空响应当成开机，不要连续重发通知。

0.4.1 对快速空响应允许在前三秒内额外发起只读请求，每个字段总计最多八次。持续失败时会跳过本次显示。若多轮查询都返回空正文，请先确认 Host 能从已有的本地 JAR 启动，备份设置后再考虑单独重启 AWTRIX 2 Host。恢复后在日志核对多条轮播记录，并观察屏幕。应用不会自动重启 Host。
