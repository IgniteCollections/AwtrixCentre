---
id: AC-01-investigate-host
workstream: WS-20261228-awtrix2
type: investigate
status: completed
created: 2026-12-28
branch: codex/per-759-awtrix2-research
baseline: 658c212f7f755d0aec7e6cf463056403aa0f6b0b
---

# 现有 Java Host 与屏幕的兼容性

目标是在保留原有时钟轮播的条件下找到最小接入方式。对照[协议笔记](../../../../awtrix2.md)中的两份固定上游资料，检查运行中的 Host、设备会话和只读查询。无历史项目测试可复用。

## 观察结果

Host 启动日志记录版本标识 2045。控制器报告 0.43，与参考源码声明一致。检查时 Host 容器运行中，重启计数为零，控制器与 Host 的 TCP 7001 连接已建立。具体芯片、板型和接线仍未实物核对。

下表各项均向管理端口 7000 的 /api/v3/basics 发送 JSON POST，正文只有 get 字段。六项均返回 HTTP 200 和 text/plain。驱动应按具体请求校验响应结构，不能依赖 Content-Type 决定是否解析 JSON。

| get | 观察到的响应 | 处理建议 |
| --- | --- | --- |
| version | 复查返回含 version 的对象，值为字符串 2045。首次响应未解析成对象 | 只接受结构正确的版本值，保留上次有效结果 |
| matrixInfo | 以设备 IP 为键的对象，内含 connected、version、latency 和传感器字段 | 按连接状态判断在线，禁止公开原始响应 |
| installedApps | 长度为 1 的数组 | 已安装不代表已加入轮播 |
| appList | 首次为长度 1 的数组，复查时正文为空 | 空正文视为查询失败，保留上次列表 |
| powerState | 含 powerState 的对象，值为 true | 与网络在线状态分开 |
| uptime | uptime 为英文时长文本 | 仅用于诊断 |

复查脚本曾假定 appList 总有首项，遇到空正文后索引失败。驱动应先检查正文、JSON 类型和数组长度。有效空数组表示本次没有条目，空正文则不能据此移除任何应用。修正脚本后重查六项均成功。appList 返回一个对象组成的数组，installedApps 返回一个字符串组成的数组。原始响应差异的原因尚未查明。

## 验证与交接

1. 在可信局域网运行下列最小查询，预期得到带 powerState 的对象。使用模拟数据覆盖连接超时、错误正文、空数组和断连，不将整份设备响应写入日志。
2. 以[市场示例](../../../../../marketplace/README.md)作为离线输入，先验证绑定、数值格式、颜色和过期撤回，再交给模拟的 /temporaryapp。运行时限制 name 前缀，防止覆盖现有应用。
3. 后续实机阶段仅使用一条短寿命测试卡片。观察一次显示、同名更新、撤回和恢复时钟。遇到未知同名应用或轮播异常时停止，不切换 Host。

```sh
curl --fail --max-time 5 -H 'Content-Type: application/json' \
  --data '{"get":"powerState"}' "${AWTRIX_HOST}/api/v3/basics"
```

本轮未发通知、未操作绘图或配置接口、未替换服务、未刷固件。7001 的主题与字节格式来自源码，尚无实机收发验证。未测试真实天气、行情或 HA 数据源。
