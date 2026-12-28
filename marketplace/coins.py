"""Public USD spot quotes. Price and rolling 24 h change always share one source."""
import json
import re
import time
from decimal import Decimal, ROUND_HALF_UP
from . import stocks

ID = 'btc-usd'  # Preserve existing installations and sound bindings.
LIMIT = 20


def symbols(items):
    if not isinstance(items,list) or not items:
        raise ValueError('请至少填写一个币种代码')
    keys = []
    for raw in items:
        if not isinstance(raw,str) or not re.fullmatch('[A-Za-z0-9]{1,8}',raw.strip()):
            raise ValueError('币种代码应为 1 至 8 位英文字母或数字，例如 BTC、ETH、SOL')
        key = raw.strip().upper()
        if key not in keys:
            keys.append(key)
    if len(keys)>LIMIT:
        raise ValueError('最多 20 个币种')
    return keys


def quote(symbol, price, pct, source, stamp=None):
    value = Decimal(str(price))
    delta = Decimal(str(pct))
    if not value.is_finite() or not Decimal('1e-12')<=value<Decimal('1e10'):
        raise ValueError('报价超出范围')
    if not delta.is_finite() or not -100<=delta<1000000:
        raise ValueError('涨跌幅无效')
    delta = delta.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    change = f'{delta:+.2f}%' if delta else '0.00%'
    if stamp is not None and not -60<=time.time()-stamp<360:
        raise ValueError('报价时间无效')
    return dict(symbol=symbol, currency='USD', raw=str(value),price=format_price(symbol,value),
                text=f'{symbol} ${value:f}  24h {change}',
                change=change, source=source, asOf=stamp, crypto=True)


def format_price(symbol,value,digits=None):
    value = Decimal(value)
    if digits is None:
        digits = 0 if symbol=='BTC' else max(2,3-value.adjusted())
    # Never let a low-priced coin round to zero.
    digits = min(12,max(digits,-value.adjusted()))
    return format(value.quantize(Decimal(1).scaleb(-digits),rounding=ROUND_HALF_UP),'f')


def fetch(symbol, request):
    key = symbols([symbol])[0]
    pair = key+'-USD'
    errors = (ValueError,KeyError,TypeError,ArithmeticError,OSError,OverflowError)
    try:
        data=json.loads(request('https://api.coinbase.com/api/v3/brokerage/market/products/'+pair))
        if data['product_id']!=pair or data.get('trading_disabled') or data.get('is_disabled'):
            raise ValueError('交易对不可用')
        return quote(key,data['price'],data['price_percentage_change_24h'],'Coinbase')
    except errors:
        pass
    try:
        data=json.loads(request('https://www.bitstamp.net/api/v2/ticker/'+key.lower()+'usd/'))
        return quote(key,data['last'],data['percent_change_24'],'Bitstamp',int(data['timestamp']))
    except errors:
        pass
    try:
        data=json.loads(request('https://api.exchange.coinbase.com/products/'+pair+'/stats'))
        if Decimal(data['volume'])<=0:
            raise ValueError('无成交')
        pct = stocks.change(Decimal(data['last']),Decimal(data['open']))
        return quote(key,data['last'],pct[:-1],'Coinbase Exchange')
    except errors:
        raise ValueError('暂无美元现货或 24 小时数据，请核对币种或稍后重试') from None
