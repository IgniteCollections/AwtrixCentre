"""AWTRIX 2 typography. Bitmasks are stored top to bottom, MSB left."""
import re

UNIT = 0x767f
W, H = 32, 8
# Six rows for every letter and numeral. Punctuation retains optical alignment.
FONT = {
    'A':'255755','B':'656556','C':'344443','D':'655556','E':'746447',
    'F':'746444','G':'344553','H':'557555','I':'722227','J':'111152',
    'K':'556655','L':'444447','M':'577555','N':'577775','O':'255552',
    'P':'655644','Q':'255573','R':'655655','S':'344116','T':'722222',
    'U':'555557','V':'555552','W':'555775','X':'552255','Y':'552222','Z':'711447',
}
GLYPHS = dict(FONT, **{' ':'00000',':':'02020','/':'11244','_':'00007',
    '=':'07070','!':'22202','?':'71202',',':'00024','|':'22222','$':'36736',
    '#':'57575','(':'24442',')':'21112','>':'42124','<':'12421','*':'05250'})
GLYPHS.update({
    '@':'75743','&':'25253','[':'64446',']':'31113','{':'32423','}':'62126',
    '^':'25000','~':'03500','\\':'44211',"'":'22000','"':'55000','`':'42000',
    ';':'02024',
})
# Six scanlines for readings, with a narrow variant for the 22-column pane.
DIGITS = dict(zip('0123456789',(
    '699996','262227','69124f','e1611e','1399f1',
    'f8e11e','688e96','f11244','696996','697116')))
COMPACT = dict(zip('0123456789',(
    '755557','262227','717447','717117','555711',
    '747117','447557','711224','757557','557117')))
# Width and row masks. A degree ring occupies the top three rows only.
MARKS = {
    '°':(3,'757000'),'°C':(4,'788887'),'°F':(4,'f8e888'),
    '%':(5,(25,26,4,8,19,3)), '.':(1,'000001'), '+':(3,'002720'),
    '-':(3,'000700'),'$':(5,(4,15,20,14,5,30)),
    'W':(5,(17,17,17,21,21,10)), 'h':(3,'446555'), 'k':(3,'445655'),
    'm':(5,(26,21,21,21,21,21)), 'A':(4,'699f99'), 'V':(4,'999996'),
    ' ':(1,'000000'),
}


def columns(text, ink, compact=False, units=False):
    """Build eight-pixel columns, preserving one empty row on both edges."""
    text=text.replace('℃','°C').replace('℉','°F')
    if units:
        text=re.sub(r'(?<=\d) *([CF])$',r'°\1',text)
    suffix=re.search(r'(?<=\d) *(?:°[CF]|[kM]?Wh?|m?[AV]|%|hPa|Hz|kHz|m/s|km/h|lx|ms|ppm)$',text) if units else None
    out=[]
    for i,ch in enumerate(text):
        if out:
            out.append([0]*H)
        unit=bool(suffix and i>=suffix.start())
        color=UNIT if unit or (units and ch in '°%$') else ink
        if ch in DIGITS:
            width,rows=(3,COMPACT[ch]) if compact else (4,DIGITS[ch])
        elif i and text[i-1]=='°' and ch in 'CF':
            width,rows=MARKS['°'+ch]
            color=UNIT
        elif ch in MARKS and (unit or not ch.isalpha()):
            width,rows=MARKS[ch]
        else:
            width,rows=3,GLYPHS[ch.upper()].ljust(6,'0')
        bits=[int(r,16) if isinstance(r,str) else r for r in rows]
        for x in range(width):
            out.append([0]+[color if row & (1<<(width-1-x)) else 0 for row in bits]+[0])
    return out


def icon(pixels, width=9):
    """Fit the lit rows into the inner six without changing the saved artwork."""
    buf=[0]*(W*H)
    rows=[y for y in range(H) if any(pixels[y*width:(y+1)*width])]
    if not rows:
        return buf
    if rows[0]>=1 and rows[-1]<=6:
        for y in rows:
            buf[y*W:y*W+width]=pixels[y*width:(y+1)*width]
        return buf
    height=rows[-1]-rows[0]+1
    top=(H-min(height,6))//2
    for y in rows:
        target=top+int((y-rows[0])*min(6,height)/height)
        for x in range(width):
            pixel=pixels[y*width+x]
            if pixel:
                buf[target*W+x]=pixel
    return buf


def reading(text, ink, artwork=None):
    """Hold short values, pan overflow without clipping the unit or sign."""
    base=icon(artwork) if artwork is not None else [0]*(W*H)
    width=22 if artwork is not None else W
    data=columns(text,ink,units=True)
    if len(data)>width:
        data=columns(text,ink,compact=True,units=True)
    end=max(0,len(data)-width)
    start=W-min(width,len(data))
    if artwork is None and not end:
        start//=2
    # Bound payloads for lengthy HA strings using whole character pages.
    if end>90:
        size=4 if artwork is not None else 6
        return [(buf,min(ms,1200)) for i in range(0,len(text),size)
                for buf,ms in reading(text[i:i+size],ink,artwork)]
    result=[]
    for offset in range(end+1):
        buf=base.copy()
        for x,col in enumerate(data[offset:offset+width],start):
            buf[x::W]=col
        result.append((buf,5000 if not end else 1600 if offset in (0,end) else 110))
    return result
