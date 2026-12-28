"""AWTRIX 2 ticker, drawn in the panel's native 32 x 8 coordinates."""
import json

from . import pixels
from .pixels import W, H

CYAN, WHITE, GREEN, RED = 0x3EFF, 0xFFFF, 0x27ED, 0xFA08


def symbol_pixels(symbol):
    label = symbol.split('.')[0]
    buf = [0]*(W*H)
    # Four columns per letter including the gutter. For 7–8 glyphs alternate
    # cyan/white on a tight grid to keep all symbols fixed and a clear gutter.
    tight=len(label)>6
    step=3 if tight else 4
    for i,ch in enumerate(label):
        ink=WHITE if tight and i%2 else CYAN
        for x,column in enumerate(pixels.columns(ch,ink,compact=True),i*step):
            buf[x::W]=column
    return buf,max(16,len(label)*step+int(tight))


def strip(value, ink):
    return pixels.columns(value,ink)


def rgb565(color):
    r,g,b = bytes.fromhex(color[1:])
    return (r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)


def change_ink(item):
    sign = item['change'][0]
    if sign not in '+-':
        return WHITE
    mode = item.get('palette','market')
    if mode == 'custom':
        return rgb565(item['upColor' if sign == '+' else 'downColor'])
    red_up = mode == 'red-up' or (mode == 'market' and item['symbol'].endswith(('.SH','.SZ','.BJ')))
    return RED if red_up == (sign == '+') else GREEN


# One seven-column mask per row. The eighth column stays dark.
COIN_MARKS = {
    'BTC': ('#F7931A', (0,0x14,0x7e,0x21,0x3e,0x21,0x7e,0)),
    'ETH': ('#91ADFF', (8,28,62,127,28,99,54,8)),
    'SOL': ('#29F5B0', (0,63,0,126,0,63,0,0)),
    'DOGE': ('#F3C747', (124,34,33,121,33,34,124,0)),
    'XRP': ('#C9EAFF', (65,34,20,8,8,20,34,65)),
    'LTC': ('#72B5FF', (8,8,18,28,48,32,63,0)),
}


def coin_pixels(symbol):
    if symbol not in COIN_MARKS:
        return symbol_pixels(symbol)
    color,rows=COIN_MARKS[symbol]
    base=[0]*(W*H)
    for y,row in enumerate(rows):
        ink=rgb565(color)
        if symbol=='SOL':
            ink=rgb565(('#29F5B0','#47C9FF','#BC69FF')[y//3])
        if symbol=='ETH' and y>=4:
            ink=rgb565('#5764FF')
        for x in range(7):
            if row & (64>>x):
                base[y*W+x]=ink
    return pixels.icon([base[y*W+x] for y in range(H) for x in range(7)],7),8


def frames(item):
    crypto = item.get('crypto',False)
    left, start = (coin_pixels if crypto else symbol_pixels)(item['symbol'])
    width = W - start
    delta = item['change']
    ink = change_ink(item)
    price = strip(item['price'], rgb565(item['priceColor']) if item.get('priceColor') else WHITE)
    change = strip(delta, ink)
    mode=item.get('displayMode','both')
    if mode in ('price','change'):
        columns=price if mode=='price' else change
        end=max(0,len(columns)-width)
        for offset in range(4-width,end+1):
            buf=left.copy()
            for x,column in enumerate(columns[max(0,offset):offset+width],start+max(0,-offset)):
                buf[x::W]=column
            yield buf, (2200 if end==0 and offset==0 else 1200 if offset in (0,end) else 110)
        return
    # Pad short values and pause at the beginning and end of each field.
    second = max(width, len(price)) + 6
    columns = price + [[0]*H]*(second-len(price)) + change
    end = second + max(0, len(change)-width)
    stops = {0, max(0, len(price)-width), second, end}
    if crypto:
        # Lead with the price, then slide into the signed 24 h change.
        stops = {max(0,len(price)-width),second,end}
        if len(price)>width:
            stops.add(0)
    for offset in range(4-width if crypto else 0,end+1):
        buf = left.copy()
        for x, column in enumerate(columns[max(0,offset):offset+width], start+max(0,-offset)):
            buf[x::W] = column
        hold = 850
        if crypto:
            hold = 1800 if (len(price) if offset<second else len(change))<=width else 1000
        yield buf, (hold if offset in stops else 110)


def commands(item):
    actions = []
    for pixels,ms in item.get("frames", frames(item)):
        actions.extend([{'type':'bmp','position':[0,0],'size':[W,H],'data':pixels},
                        {'type':'show'},{'type':'wait','ms':ms}])
    return {'draw':actions+[{'type':'exit'}]}


def notification(item):
    return {'drawing':True,'data':json.dumps(commands(item),separators=(',',':')),
            'repeat':1,'force':False}
