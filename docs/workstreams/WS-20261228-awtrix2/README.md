# AWTRIX 2 集成

首次建库，无历史实现。保留现有 Host 和控制器，通过应用接口逐步验证第三方数据展示。

| 记录 | 状态 | 结论 |
| --- | --- | --- |
| [AC-01 接口与协议](changes/AC-01-investigate-host/change.md) | 调研完成 | 先用 Host 应用接口，控制器驱动留作后续独立验证 |

[AC-02 V0.1](changes/AC-02-implement-v01/change.md) 在原 Host 上用一次性通知验证了实际轮播。后续先读[运行说明](../../../README.md)与[插件契约](../../plugins.md)。不要将早期临时应用提案当成已部署的驱动。

[AC-03 插件市场](changes/AC-03-implement-market/change.md) 支持安装、导入、配置和卸载。清单与投稿约定见[开发指南](../../plugins.md)。

[AC-04 股票行情](changes/AC-04-implement-stocks/change.md) 复用市场和本地实例配置，增加美股、澳股与 A 股报价。

[AC-05 股票横滚](changes/AC-05-fix-stock-scroll/change.md) 根据实机反馈改用等高数字，仅滚动代码右侧的数值。

[AC-06 配色与预览](changes/AC-06-modify-stock-palette/change.md) 增加跨机型预览、按市场配色和报价时间校验。

[AC-07 天气图标](changes/AC-07-modify-weather-icons/change.md) 在固定图标旁显示温度，保留原 HA 数据源。

[AC-08 实体按键与音效](changes/AC-08-implement-controls/change.md) 连接 AWTRIX 2 控制器按键，并为每个轮播实例提供手动音效与本地文件库。

[AC-09 HA 实体与事件](changes/AC-09-implement-ha-events/change.md) 提供每张卡片的图标、颜色、推送条件、中键动作和音效配置。

[AC-10 BTC 横滚](changes/AC-10-modify-btc-scroll/change.md) 左侧固定橙色比特币标记，右侧滚动美元价格。

[AC-11 多币种行情](changes/AC-11-implement-multicoin/change.md) 支持美元现货自选列表、固定币标、24 小时涨跌幅和配色。

[AC-12 HA 房间与设备](changes/AC-12-implement-ha-browser/brief.md) 支持从房间、设备选择实体和属性，按内容建议可覆盖的图标、单位和精度。

[AC-13 管理后台与 HomeAssistant助手](changes/AC-13-modify-console/brief.md) 分离设备预览、插件市场、日志、设置，支持设备主实体推荐和本地限量日志。

[AC-14 电池滚动显示](changes/AC-14-modify-battery/brief.md) 在 HomeAssistant助手中支持剩余容量、百分比和双读数三种横滚模式。

[AC-15 多代码自选管理](changes/AC-15-modify-watchlists/brief.md) 改用逐项添加、批量校验、调整顺序和单项编辑。

[AC-16 行情编辑器和设备图标](changes/AC-16-modify-plugin-editor/brief.md) 按代码设置显示内容与配色，预览 32×8 点阵，导入并试显设备图标。

[AC-17 开源图库和全站改版](changes/AC-17-modify-library/brief.md) 集成 Open Iconic、试显导入和跟随系统外观。

[AC-18 HA 自动匹配图库](changes/AC-18-modify-auto-icons/brief.md) 根据设备与显示字段匹配，保留手动选择。

[AC-19 共享目录和 GHCR](changes/AC-19-modify-distribution/brief.md) 拆分插件与图标分发，增加保留配置升级、自动检查与镜像发布。

[AC-20 修复时钟独占轮播](changes/AC-20-fix-rotation/brief.md) 处理旧 Host 连续空响应。

[AC-21 V0.5 像素规范](changes/AC-21-modify-pixels/brief.md) 所有插件共用六行绘制区和单位字模。
