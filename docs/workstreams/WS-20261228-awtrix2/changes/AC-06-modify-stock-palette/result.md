31 项测试通过。浏览器在隔离的示例行情下验证三市场方向、两种统一模式、自选颜色保存后重载、手机宽度及 AWTRIX 3 离线禁止发送。实际 Mac Docker 继续使用 AAPL 和 AWTRIX 2，行情源返回报价并生成 46 帧。AWTRIX 3 没有接入。

独立 Python 缺少 CA 根证书，首次五个请求均失败。用系统 curl 保持证书校验后，同样五个代码从 Yahoo Finance 和腾讯行情返回。只验证当次可用，不能承诺实时或长期稳定。详见 design/validation-evidence/manifest.json。
