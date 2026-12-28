"""AWTRIX 2 ticker, drawn in the panel's native 32 x 8 coordinates."""
import json

W, H = 32, 8
# Five rows of three bits per character.
FONT = {
    'A':'25755','B':'65656','C':'34443','D':'65556','E':'74647',
    'F':'74644','G':'34553','H':'55755','I':'72227','J':'11152',
    'K':'55655','L':'44447','M':'57755','N':'57775','O':'25552',
    'P':'65644','Q':'75573','R':'65655','S':'34216','T':'72222',
    'U':'55557','V':'55552','W':'55775','X':'55255','Y':'55222','Z':'71247',
    '0':'75557','1':'26227','2':'71747','3':'71717','4':'55711',
    '5':'74717','6':'74757','7':'71122','8':'75757','9':'75717',
    '+':'02720','-':'00700','%':'51245','.':'00002'
}
SMALL = dict(zip('0123456789',['757','622','347','737','571','643','477','712','777','771']))
CYAN, WHITE, GREEN, RED = 0x3EFF, 0xFFFF, 0x27ED, 0xFA08


def glyph(buf, ch, x, y, ink, small=False):
    rows = SMALL.get(ch) if small else None
    if not rows:
        rows = FONT[ch]
        if small:
            rows = rows[0::2]
    for dy, row in enumerate(rows):
        for dx in range(3):
            if int(row) & (4 >> dx):
                buf[(y+dy)*W+x+dx] = ink


def symbol_pixels(symbol):
    label = symbol.split('.')[0]
    buf = [0]*(W*H)
    if len(label) <= 4:
        for i,ch in enumerate(label):
            x = i*4
            glyph(buf,ch,x,1,CYAN)
        return buf, 16
    split = (len(label)+1)//2
    for y, part in ((0,label[:split]),(5,label[split:])):
        for i,ch in enumerate(part):
            glyph(buf,ch,i*4,y,CYAN,True)
    return buf, 4*split


# Each hex digit describes one row of a four-column, seven-pixel glyph.
DIGITS = {
    '0':'6999996', '1':'2622227', '2':'691248f', '3':'e11611e',
    '4':'1399f11', '5':'f88e11e', '6':'688e996', '7':'f112244',
    '8':'6996996', '9':'6997116', '+':'0027200', '-':'000f000',
    '.':'00000cc',
}


def strip(value, ink):
    columns = []
    for ch in value:
        if columns:
            columns.append([0]*H)
        if ch == '%':
            for mask in (0x62, 0x64, 0x08, 0x13, 0x23):
                columns.append([ink if mask & (64 >> y) else 0 for y in range(H-1)] + [0])
            continue
        for x in range(2 if ch == '.' else 4):
            columns.append([ink if int(row,16) & (8 >> x) else 0
                            for row in DIGITS[ch]] + [0])
    return columns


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


def bitcoin_frames(value):
    """Orange, stationary seven-column Bitcoin mark and a 24-column USD strip."""
    if len(value)>18 or not value.replace('.', '', 1).isdigit() or not value.isascii():
        raise ValueError('比特币价格格式无效')
    orange = rgb565('#F7931A')
    mark = (0x14,0x7e,0x21,0x3e,0x21,0x21,0x7e,0x14)
    base = [0]*(W*H)
    for y,row in enumerate(mark):
        for x in range(7):
            if row & (64>>x):
                base[y*W+x] = orange

    start = 8
    width = W-start
    columns = strip(value, WHITE)
    # Bring in the leading digit from the right. Five whole digits fit exactly.
    first = min(0,(len(columns)-width)//2)
    last = max(first,len(columns)-width)
    for offset in range(4-width,last+1):
        buf = base.copy()
        for x in range(width):
            i = offset+x
            if 0<=i<len(columns):
                buf[start+x::W] = columns[i]
        hold = 2400 if first==last else 1200
        yield buf, (hold if offset in (first,last) else 110)


def frames(item):
    left, start = symbol_pixels(item['symbol'])
    width = W - start
    delta = item['change']
    ink = change_ink(item)
    price = strip(item['price'], WHITE)
    change = strip(delta, ink)
    # Pad short values and pause at the beginning and end of each field.
    second = max(width, len(price)) + 6
    columns = price + [[0]*H]*(second-len(price)) + change
    end = second + max(0, len(change)-width)
    stops = {0, max(0, len(price)-width), second, end}
    for offset in range(end+1):
        buf = left.copy()
        for x, column in enumerate(columns[offset:offset+width], start):
            buf[x::W] = column
        yield buf, (850 if offset in stops else 110)


def commands(item):
    actions = []
    for pixels,ms in item.get("frames", frames(item)):
        actions.extend([{'type':'bmp','position':[0,0],'size':[W,H],'data':pixels},
                        {'type':'show'},{'type':'wait','ms':ms}])
    return {'draw':actions+[{'type':'exit'}]}


def notification(item):
    return {'drawing':True,'data':json.dumps(commands(item),separators=(',',':')),
            'repeat':1,'force':False}
