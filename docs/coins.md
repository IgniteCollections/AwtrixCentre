# 数字货币行情

1. 在[轮播页](http://127.0.0.1:7082/)编辑原 BTC 卡片，或从插件市场安装「数字货币行情」。升级旧版时需同步更新本地程序，仅刷新目录不会更新内置适配器。
2. 默认只保留 BTC。点快捷按钮，或在「币种代码」输入 BTC、ETH、SOL 等代码。逗号、空格、换行均可。用 1 至 8 位英文字母或数字，不要带交易对后缀。重复项按首次输入顺序去重，所有组合计最多 20 种。删除代码并保存即可移除。
3. 默认绿涨红跌，可反转或自选两种颜色。选择自动精度时 BTC 显示整数，其他币种按价格调整。手动精度为 0 至 8 位，过小的价格会增加小数位以避免显示为零。
4. 保存后按顺序轮播，左侧 BTC、ETH、SOL、XRP、DOGE、LTC 有专属图标，其他币种固定显示代码。右侧先显示美元价，再显示过去 24 小时的涨跌幅，持平为白色。中键默认重播，可改为「下一币种」。

## 数据与时效

按代码请求 [Coinbase 美元交易对](https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/public/get-public-product) 的价格和 24 小时百分比。失败时尝试 [Bitstamp Ticker](https://www.bitstamp.net/api/) 的 last 和 percent_change_24，再尝试 [Coinbase Exchange 24 小时统计](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-stats) 的 last 与 open。最后一种方式按 (last − open) / open × 100 计算。每次使用同一来源的一份响应，不使用股票前收或稳定币报价代替美元现货。

无需 API Key。仅向提供商发送代码，不共享 HA 令牌。不同交易所可能有价差，服务可能限流、延迟或下架币种。每 120 秒尝试更新，抓取后最多使用 360 秒。未返回报价时间时仅显示抓取时间。无有效价格或 24 小时数据时跳过该币种，不影响其他币种。仅供信息展示。
