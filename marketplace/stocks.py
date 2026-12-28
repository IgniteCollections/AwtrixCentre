"""Platform-owned provider for the stock_quote binding. No user-supplied URLs."""
import json
import re
import time
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP

LIMIT = 20


def normalize(raw):
    if not isinstance(raw, str):
        raise ValueError('股票代码必须是文本')
    original = raw.strip().upper()
    ticker = original
    if ticker.startswith(('AU:', 'ASX:')):
        ticker = ticker.split(':', 1)[1] + '.AX'
    if re.fullmatch(r'[A-Z0-9]{2,6}\.AX', ticker):
        return ticker
    if ticker.startswith('US:'):
        ticker = ticker[3:]
    if re.fullmatch(r'[A-Z]{1,5}([.-][A-Z])?', ticker):
        return ticker.replace('.', '-')
    match = re.fullmatch(r'(?:(SH|SS|SZ|BJ):?)?([0-9]{6})(?:\.(SH|SS|SZ|BJ))?', ticker)
    if match:
        prefix, code, suffix = match.groups()
        exchange = ('SH' if code.startswith('6') else 'SZ' if code.startswith(('0','3'))
                    else 'BJ' if code.startswith(('4','8','92')) else None)
        if exchange and not (prefix and suffix) and (prefix or suffix or exchange).replace('SS','SH') == exchange:
            return code + '.' + exchange
    raise ValueError('代码或市场不匹配：'+original[:25]+'，请用 AAPL、BHP.AX 或 600519.SH')


def symbols(items):
    if not isinstance(items, list) or not items:
        raise ValueError('请至少填写一个股票代码')
    keys = list(dict.fromkeys(normalize(ticker) for ticker in items))
    if len(keys) > LIMIT:
        raise ValueError(f'每组最多 {LIMIT} 只股票')
    return keys


def change(price, previous):
    for value in (price, previous):
        if not value.is_finite() or value <= 0:
            raise ValueError('价格或前收无效')
    pct = ((price - previous) * 100 / previous).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
    return f'{pct:+.2f}%' if pct else '0.00%'


def currency(symbol):
    if symbol.endswith('.AX'):
        return 'AUD'
    if symbol.endswith(('.SH','.SZ','.BJ')):
        return 'CNY'
    return 'USD'


def quote(symbol, price, prior, stamp, precision=2):
    price, prior = Decimal(str(price)), Decimal(str(prior))
    pct = change(price, prior)
    digits = max(2, min(int(precision), 4))
    value = str(price.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))
    return {'symbol':symbol, 'price':value, 'currency':currency(symbol),
            'change':pct, 'asOf':int(stamp), 'text':f'{symbol} {value} {pct}'}


def yahoo(symbol, result):
    meta = result['meta']
    expected = symbol.replace('.SH','.SS')
    if meta['symbol'].upper() != expected or meta['currency'] != currency(symbol):
        raise ValueError('市场或币种不匹配')
    if meta.get('instrumentType', 'EQUITY') != 'EQUITY':
        raise ValueError('请输入股票代码')
    stamp = int(meta['regularMarketTime'])
    price = meta['regularMarketPrice']
    # A month chart's chartPreviousClose precedes the entire window. The last
    # two candles can also represent the same session. Compare local dates.
    zone = timezone(timedelta(seconds=meta['gmtoffset']))
    today = datetime.fromtimestamp(stamp, zone).date()
    closes = result['indicators']['quote'][0]['close']
    prior = None
    digits = min(4,max(2, int(meta.get('priceHint',2))))
    for ts, value in reversed(list(zip(result['timestamp'],closes))):
        if value is not None and datetime.fromtimestamp(ts,zone).date() < today:
            prior = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
            break
    if prior is None:
        raise ValueError('未获取到前一交易日收盘价')
    return dict(quote(symbol,price,prior,stamp,digits),source='Yahoo Finance')


def tencent(symbol, body):
    code, suffix = symbol.split('.')
    key = suffix.lower() + code
    fields = body.decode('gb18030').strip().split('~')
    if len(fields) < 31 or not fields[0].startswith('v_'+key+'=') or fields[2] != code:
        raise ValueError('未找到该 A 股代码')
    stamp = datetime.strptime(fields[30],'%Y%m%d%H%M%S').replace(
        tzinfo=timezone(timedelta(hours=8))).timestamp()
    return dict(quote(symbol,fields[3],fields[4],stamp),source='腾讯行情')


def fetch(symbol, request):
    symbol = normalize(symbol)
    if currency(symbol)=='CNY':
        key = symbol[-2:].lower()+symbol[:6]
        try:
            return check_time(tencent(symbol, request('https://qt.gtimg.cn/q='+key)),time.time())
        except (OSError, ValueError, ArithmeticError):
            if symbol.endswith('.BJ'):
                raise ValueError('北交所报价不可用，请核对代码') from None
    ticker = symbol.replace('.SH','.SS')
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/'+ticker+'?interval=1d&range=1mo'
    try:
        chart = json.loads(request(url))['chart']
        return check_time(yahoo(symbol, chart['result'][0]),time.time())
    except (OSError, KeyError, IndexError, TypeError, ArithmeticError):
        raise ValueError('暂无行情，请检查代码或稍后重试') from None


def palette(card):
    mode = card.get('palette', 'market')
    if mode not in ('market', 'red-up', 'green-up', 'custom'):
        raise ValueError('请选择涨跌配色')
    values = {'palette':mode}
    if mode == 'custom':
        for name in ('upColor','downColor'):
            raw = card.get(name)
            if not isinstance(raw,str) or not re.fullmatch('#[a-fA-F0-9]{6}',raw):
                raise ValueError('请为涨跌分别选择颜色')
            values[name] = raw.upper()
    return values


def check_time(item, now):
    # A successful HTTP request can still contain a stale trade.
    age = now - item['asOf']
    if age < -300:
        raise ValueError('报价时间超前，请检查系统时钟')
    if age >= 7*86400:
        raise ValueError('报价超过 7 天，暂停展示')
    return item
