"""HA card display, validated actions and edge-triggered event rules."""
import json
import re
from decimal import Decimal, InvalidOperation
from . import ticker, weather

ICONS = {
    'temperature':weather.THERMOMETER,
    'solar':('..Y....Y.','Y..YYYY..','...YYYY.Y','.IIIIIII.','.BBIBBIB.','IIIIIIII.','BBIBBIBB.','...WW....'),
    'plug':('..W...W..','..W...W..','.YYYYYYY.','.YOOOYOY.','..YYYYY..','...YYY...','....W....','....WWWW.'),
    'wifi':('..BBBBB..','.B.....B.','B..III..B','..I...I..','.I..B..I.','...B.B...','.........','....W....'),
    'server':('.IIIIIII.','.B...BGB.','.BBBBBBB.','.........','.IIIIIII.','.B...BYB.','.BBBBBBB.','.........'),
    'camera':('...WWW...','.WWWWWWW.','WWBBBBBWW','W.BIIIB.W','W.BIWIB.W','W.BIIIB.W','WWBBBBBWW','.........'),
    'car':('..IIIII..','..B...B..','.B.....B.','BBBBBBBBB','BYYBBBYYB','BBBBBBBBB','.WW...WW.','.........'),
    'snow':('....I....','.I..I..I.','..I.I.I..','IIIIWIIII','..I.I.I..','.I..I..I.','....I....','.........'),
    'fire':('....R....','...RR....','..ROR.R..','..ROORR..','.ROOYORR.','.ROYMYOR.','..RYYYR..','...RRR...'),
    'washer':('.WWWWWWW.','.WBBBWRW.','.WWWWWWW.','.WWBBBWW.','.WBIIBBW.','.WBBBIBW.','.WWBBBWW.','.WWWWWWW.'),
    'plant':('....GGGG.','....GIGG.','GGG.GGG..','GIGGG....','.GGGG....','....G....','..OOOOO..','...OOO...'),
    'speaker':('....W....','...WW..B.','.WWWW...B','.WWWW.B.B','.WWWW.B.B','.WWWW...B','...WW..B.','....W....'),
    'water':('....I....','...IBB...','..IBBBB..','.IBBBBBB.','..BBBBB..','.........','BB..BB..B','..BB..BB.'),
    'fan':('...BB....','...BB....','....B.BB.','.BBBWBIB.','.BIBWBBB.','.BB.B....','....BB...','....BB...'),
    'lock':('...YYY...','..Y...Y..','..Y...Y..','.YYYYYYY.','.YYY.YYY.','.YYY.YYY.','.YYYYYYY.','.........'),
    'media':('.........','BBBBBBBBB','B..W....B','B..WWW..B','B..W....B','BBBBBBBBB','....B....','..BBBBB..'),
    'humidity':('....B....','...BB....','..BBB....','.BBBBB...','.BWBBBI..','.BWWBBI..','..BBBB...','...II....'),
    'light':('...YYY...','..YMMMY..','.YMMWMMY.','.YMMWMMY.','..YMMMY..','...YYY...','...GGG...','....G....'),
    'door':('.YYYYYY..','.YO...Y..','.YO...Y..','.YO.W.Y..','.YO...Y..','.YO...Y..','.YO...Y..','GYYYYYYG.'),
    'battery':('.........','GGGGGGGG.','G......G.','GYY.II.GG','GYY.II.GG','G......G.','GGGGGGGG.','.........'),
    'power':('....YYY..','...YYY...','..YYY....','.YYYYYYY.','....YYY..','...YY....','..YY.....','..Y......'),
    'motion':('....YY...','....YY...','...II..I.','.IIIIII..','.I.II....','...III...','..I..I...','.I...II..'),
    'switch':('.........','..IIIII..','.I.....I.','I....WW.I','I....WW.I','.I.....I.','..IIIII..','.........'),
    'home':('....R....','...RRR...','..RRRRR..','.RRRRRRR.','..W...W..','..W.Y.W..','..W.Y.W..','..WWWWW..'),
    'bell':('....Y....','...YYY...','..YYYYY..','..YWYYY..','..YWYYY..','.YYYYYYY.','.........','....O....'),
}
PREVIEW = {name:[weather.COLORS.get(ch,0) for row in rows for ch in row] for name,rows in ICONS.items()}
GLYPHS = dict(ticker.FONT, **{' ':'00000',':':'02020','/':'11244','_':'00007',
    '=':'07070','!':'22202','?':'71202',',':'00024','|':'22222','$':'36736',
    '#':'57575','(':'24442',')':'21112','>':'42124','<':'12421','*':'05250'})
WRITABLE = ('light','switch','fan','input_boolean')
ACTIONS = ('toggle','turn_on','turn_off')
RULES = ('off','change','equals','below','above','event')


def validate(card, custom=None):
    mode=card.get('batteryMode')
    if mode is not None:
        if mode not in ('capacity','percent','both') or card.get('path'):
            raise ValueError('请使用电池实体状态及有效显示模式')
        soc=card.get('socEntity','')
        if not isinstance(soc,str) or (soc and not re.fullmatch(r'[a-z0-9_]+[.][a-z0-9_]+',soc)):
            raise ValueError('请选择有效的电量百分比实体')
        if mode=='both' and (not soc or soc==card['entity']):
            raise ValueError('请分别选择剩余容量和百分比实体')
    icon = card.get('icon','auto')
    if icon not in ('auto','none',*ICONS) and icon not in (custom or {}):
        raise ValueError('请选择图标')
    color = card.get('color','#43E38A')
    if not isinstance(color,str) or not re.fullmatch('#[0-9a-fA-F]{6}',color) or not ticker.rgb565(color):
        raise ValueError('请选择在屏幕上可见的颜色')
    action = card.get('middle','repeat')
    if action not in ('repeat','refresh') and not (
        action in ACTIONS and card['entity'].split('.')[0] in WRITABLE):
        raise ValueError('此实体不支持该中键动作')
    rule = card.get('push','off')
    arg = card.get('trigger','')
    gap = card.get('cooldown',60)
    if rule not in RULES or type(gap) is not int or not 10<=gap<=86400:
        raise ValueError('推送间隔应为 10 至 86400 秒')
    if not isinstance(arg,str) or len(arg)>128 or (rule=='equals' and not arg.strip()):
        raise ValueError('请填写触发值')
    if rule=='event' and (not re.fullmatch('[a-z0-9_]{1,64}',arg) or arg=='state_changed'):
        raise ValueError('请填写自定义事件名，实体变化请选状态推送')
    if rule in ('above','below'):
        number(arg)


def number(value):
    try:
        n=Decimal(value)
        if n.is_finite():
            return n
    except (ValueError,TypeError,InvalidOperation):
        pass
    raise ValueError('请填写有效数字')


def matches(card, old, new):
    mode=card.get('push','off')
    if old==new:
        return False
    if mode=='change':
        return True
    if mode=='equals':
        return new==card['trigger']
    if mode in ('above','below'):
        bound=number(card['trigger'])
        a,b=number(old),number(new)
        return a<=bound<b if mode=='above' else a>=bound>b
    return False


def icon_name(card,state):
    name=card.get('icon','auto')
    if name!='auto':
        return name
    domain=card['entity'].split('.')[0]
    kind=state.get('attributes',{}).get('device_class')
    if domain=='camera':
        return 'camera'
    if kind in ('smoke','heat'):
        return 'fire'
    if kind=='moisture':
        return 'water'
    if kind=='signal_strength':
        return 'wifi'
    if kind=='outlet':
        return 'plug'
    if kind in ICONS:
        return kind
    if kind in ('window','garage_door','opening'):
        return 'door'
    if kind in ('energy','current','voltage'):
        return 'power'
    if kind in ('occupancy','presence'):
        return 'motion'
    if domain in ('climate','water_heater'):
        return 'temperature'
    if domain in ('cover','lock','fan','media_player','input_boolean'):
        return {'cover':'door','lock':'lock','fan':'fan','media_player':'media','input_boolean':'switch'}[domain]
    if domain in ('light','switch'):
        return domain
    if state.get('attributes',{}).get('unit_of_measurement') in ('°C','°F'):
        return 'temperature'
    return 'home'


def frames(name,text,color,pixels=None):
    ink=ticker.rgb565(color)
    base=[0]*256
    for i,pixel in enumerate(PREVIEW[name] if pixels is None else pixels):
        base[(i//9)*32+i%9]=pixel
    text=text.upper()
    # Keep numeric readings and their unit on a common seven-row baseline.
    if all(ch in weather.FONT or ch=='%' for ch in text) and len(text)<=6:
        width=sum(2 if ch=='.' else 4 for ch in text)-1
        if width<=22:
            x=32-width
            for ch in text:
                size=1 if ch=='.' else 3
                for y,bits in enumerate(weather.FONT.get(ch,'5512245')):
                    for dx in range(size):
                        if int(bits)&(1<<(size-1-dx)):
                            base[y*32+x+dx]=ink
                x+=size+1
            return [(base,5000)]
    # Uncommon punctuation keeps the Host text path instead of losing characters.
    if any(c not in GLYPHS for c in text):
        return []
    pages=[]
    for i in range(0,len(text),6):
        buf=base.copy()
        part=text[i:i+6]
        for j,ch in enumerate(part):
            x=9+(6-len(part))*2+j*4
            for y,bits in enumerate(GLYPHS[ch],1):
                for dx in range(3):
                    if int(bits)&(4>>dx):
                        buf[y*32+x+dx]=ink
        pages.append((buf,5000 if len(text)<=6 else 1800))
    return pages


def stream(response,active=lambda:True):
    while active() and (line:=response.readline(524289)):
        if len(line)>524288:
            while line and not line.endswith(b'\n'):
                line=response.readline(524289)
            continue
        if line.startswith(b'data: {'):
            try:
                event=json.loads(line[6:])
            except (ValueError,RecursionError):
                continue
            if isinstance(event,dict) and isinstance(event.get('data'),dict):
                yield event


def battery_frames(values, color):
    """Pin the nine-column battery and pan readings at market ticker speed."""
    ink = ticker.rgb565(color)
    base = [0] * 256
    for i, pixel in enumerate(PREVIEW['battery']):
        base[(i // 9) * 32 + i % 9] = pixel
    start = 10
    width = ticker.W - start
    blank = [0] * ticker.H
    columns, stops = [], {}
    for value in values:
        if columns:
            columns += [blank] * 6
        pos = len(columns)
        digits = ticker.strip(value.removesuffix('kWh'), ink)
        columns += digits
        stops[pos] = 1600
        if value.endswith('kWh'):
            for ch in 'KWH':
                columns.append(blank)
                for mask in (4, 2, 1):
                    columns.append([0] + [ink if int(row) & mask else 0
                                          for row in ticker.FONT[ch]] + [0, 0])
        stops[max(pos, len(columns)-width)] = 1600
        columns += [blank] * max(0, pos+width-len(columns))
    for offset in range(4-width, len(columns)-width+1):
        buf = base.copy()
        for x in range(width):
            if offset+x >= 0:
                buf[start+x::32] = columns[offset+x]
        yield buf, stops.get(offset, 110)
