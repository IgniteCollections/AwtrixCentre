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
        # Keep an empty gutter before the price. Use two shades when stems touch.
        for i,ch in enumerate(label):
            x = i*4 if len(label)<4 else (0,3,7,10)[i]
            glyph(buf,ch,x,1,CYAN if i%2==0 else 0xBFFF)
        return buf, 14
    split = (len(label)+1)//2
    for y, part in ((0,label[:split]),(5,label[split:])):
        for i,ch in enumerate(part):
            glyph(buf,ch,i*4,y,CYAN,True)
    return buf, 4*split


def value_pixels(value, ink, start):
    whole, _, fraction = value.rstrip('%').partition('.')
    suffix = '%' if value.endswith('%') else ''
    right = fraction + suffix
    count = len(whole + right)
    if count*3 > W-start:
        # Compact unusually large prices, never silently drop integer digits.
        from decimal import Decimal, ROUND_HALF_UP
        number = Decimal(value.rstrip('%'))
        if not suffix and abs(number) >= 1000:
            unit, scale = ('M',1000000) if abs(number)>=1000000 else ('K',1000)
            short = (number / scale).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
            return value_pixels(str(short)+unit, ink, start)
        if len(fraction)>1:
            short = number.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
            sign = '+' if value.startswith('+') else ''
            return value_pixels(sign+str(short)+suffix, ink, start)
        raise ValueError('超出股票卡片显示范围')
    # Use a 1 px gap wherever space permits. Cents are raised, leaving their
    # decimal marker on the bottom scanline; the label area is never touched.
    gaps = min(W-start-count*3, count-2)
    x = W-count*3-gaps
    buf = [0]*(W*H)
    for i,ch in enumerate(whole+right):
        if i==len(whole):
            buf[7*W+x] = ink
        glyph(buf,ch,x,2 if i<len(whole) else 0,ink)
        x += 3
        if gaps and i+1!=len(whole):
            x += 1
            gaps -= 1
    return buf


def frames(item):
    left, start = symbol_pixels(item['symbol'])
    delta = item['change']
    ink = GREEN if delta.startswith('+') else RED if delta.startswith('-') else WHITE
    price = value_pixels(item['price'],WHITE,start)
    change = value_pixels(delta,ink,start)
    for shift in (0,2,4,6,8):
        buf = left.copy()
        for y in range(H):
            layer = price if y+shift<H else change
            row = (y+shift)%H
            buf[y*W+start:(y+1)*W] = layer[row*W+start:(row+1)*W]
        yield buf, (2100 if shift in (0,8) else 90)


def commands(item):
    actions = []
    for pixels,ms in frames(item):
        actions.extend([{'type':'bmp','position':[0,0],'size':[W,H],'data':pixels},
                        {'type':'show'},{'type':'wait','ms':ms}])
    return {'draw':actions+[{'type':'exit'}]}


def notification(item):
    return {'drawing':True,'data':json.dumps(commands(item),separators=(',',':')),
            'repeat':1,'force':False}
