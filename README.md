# AwtrixCentre · V0.3

在 AWTRIX 2 时钟上轮播 Home Assistant 实体、天气、BTC 美元报价和[美股、澳股及 A 股](docs/stocks.md)。单个 Docker 服务包含本地管理页面和调度器，沿用现有 Java Host，无需刷机。非官方社区项目。
管理页可以切换 AWTRIX 2 和 AWTRIX 3 离线预览，实际轮播仍只发送到 AWTRIX 2。股票支持按市场、红涨绿跌、绿涨红跌和自定义颜色。

## 启动

1. 准备正在运行的 AWTRIX 2 Host、可从容器访问的 Home Assistant 和 Docker Compose。在仓库根目录运行 `docker compose up -d`。使用官方 Python Alpine 镜像，只读挂载仓库内的服务、静态网页和清单。
2. 打开 [本机管理页](http://127.0.0.1:7082/)。填写 Host 根地址（通常端口 7000）、HA 根地址及访问令牌，保存并连接。容器内 localhost 指向容器自身。
3. 打开[插件市场](http://127.0.0.1:7082/#market)，安装或导入清单，选择“配置”。已有插件也能通过轮播页的“添加插件”建立新实例。HA 可按名称或 ID 搜索实体，选择状态或属性。天气使用已有 weather 实体，BTC 直接查询公网行情。点击列表名称可修改，关闭开关暂停单项。
4. 查看文字预览，点“立即显示”将单条消息排入原生队列。原生应用结束后才能看到。常规轮播默认每 22 秒提交一条，保留原生时钟。需要暂停全部服务时运行 `docker compose stop`，恢复用 `docker compose start`。

## 例子

| 插件 | 选择 | 配置 | 示例输出 |
| --- | --- | --- | --- |
| HA 温度 | sensor.room_temperature 的状态 | IN {value}C，1 位小数，源单位 °C | IN 22.2C |
| HA 门磁 | binary_sensor.door 的状态 | DOOR {value}，分行填写 on=OPEN 和 off=CLOSED | DOOR OPEN |
| HA 媒体 | media_player.speaker 的 /media_title | {value}，原文 | Radio |
| 天气 | weather.home | 彩色天气图标与摄氏温度，静止显示约 5 秒 | ☀️ 24.5°C |
| 股票行情 | AAPL、BHP.AX、600519.SH | 左侧固定代码，右侧价格与涨跌幅向左滚动 | AAPL 102.50 → +2.50% |
| BTC | BTC 美元价 | 自动选用可用报价源 | BTC $62001 |

HA 支持任意域的状态和属性中的标量，包括数组里的字段。仅能读取当前令牌有权限的内容。图片、摄像头视频、整份对象、历史曲线及控制服务不在范围内。此版本使用原屏英数文本，最长 80 字符。中文等非 ASCII 值需按完整值配置英文映射；不会将无法渲染的字符直接投到设备。

## 运行与隐私

- 只在本机 127.0.0.1:7082 提供管理页，无远程登录保护。不要对外映射。运行账户和本机其他进程可能访问展示内容。HA 连接优先使用 HTTPS，普通 HTTP 只适合受信内网。
- 在页面输入的令牌保存在 Docker settings 卷中的私有设置文件，未加密，不回传浏览器。也可在私有 Compose 覆盖文件中把令牌文件只读挂载到 /run/ha-token，同时设置 AC_HA_URL 为对应 HA 根地址，输入框留空。切换 HA 地址不会带走旧令牌。不要提交覆盖文件或真实配置。
- 服务轮询已启用条目。选择实体时读取 HA 实体列表，单个实体按需读取属性路径。屏幕预览模拟文本，不能证明面板实际点亮。管理页在线状态来自 MatrixInfo。
- BTC 每 120 秒查询一次，按 Coinbase、Kraken、CoinGecko 顺序选择可用报价。不同来源有价差。天气每 300 秒从 HA 刷新，普通实体每 60 秒。刷新失败暂停该项，绝不以零填充。已排入 Host 的短时通知不会被强制撤回。
- 容器上限 96 MiB、0.35 CPU。Docker Desktop 停止或主机休眠期间暂停更新。默认不启用外部脚本。修改挂载的程序文件后重新创建服务以载入更新。

[市场使用说明](marketplace/README.md) · [开发约定](docs/plugins.md) · [协议笔记](docs/awtrix2.md) · [初次实测](docs/workstreams/WS-20261228-awtrix2/changes/AC-01-investigate-host/change.md)

本项目不分发原版 Java 程序、固件或家庭配置。项目许可尚待确定。

## 按键与提示音

1. 在「屏幕轮播」打开「实体按键」，连接 AWTRIX 2 Host 的控制器 MQTT 端口，默认为 7001。左、右短按循环切换启用的插件，中键短按默认重播，股票也能设置成下一只。长按中键保留给原系统菜单。仅在可信局域网使用，原 Host 仍会处理这些按键。页面三键也可以单独使用。
2. 打开任意插件的「按键与提示音」。内置轻点、水滴、双响，编号 0101 至 0103。可上传 16 个 MP3，编号 0104 至 0119，每个不超过 256 KB。文件只保存在本机 settings 卷。本机试听不需要设备。
3. [下载本机音效包](http://127.0.0.1:7082/sounds.zip)，解压后将 MP3 文件夹中的所需文件复制到 DFPlayer 存储卡的 MP3 目录。先备份同名文件，避免覆盖已有提示音。原版 [soundfile 接口](https://github.com/awtrix/AWTRIX2.0-Docs/blob/master/en-en/api.md#soundfile) 只按编号播放，不能无线写卡。设备需装配 DFPlayer、扬声器和存储卡，不会自动检查文件或改变音量。
4. 确认设备试听后保存插件。默认静音。选好音效后默认仅手动显示时播放，也可以开启每次轮播播放。移除本地音效不删除卡上文件，同一编号重新上传后需重新同步。
