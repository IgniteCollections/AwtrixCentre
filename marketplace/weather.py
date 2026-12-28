"""Static 32×8 weather tile. The condition occupies the first nine columns."""
from .ticker import WHITE, W, H

COLORS = {'Y':0xff60,'O':0xfc00,'W':WHITE,'G':0x9d79,'B':0x259f,
          'I':0x7fff,'R':0xfa48,'M':0xffac}
SKY = ('...WWW...','..WWWWW..','.WWWWWWW.','WWWWWWWWW','.GGGGGGG.')
STORM = tuple(row.replace('W','G') for row in SKY)
ICONS = {
    'sunny': ('....Y....','.Y..Y..Y.','...OOO...','Y.OYYYO.Y',
              'Y.OYYYO.Y','...OOO...','.Y..Y..Y.','....Y....'),
    'clear-night': ('...MMM...','..MM...W.','.MM......','.MM......',
                    '.MM.....W','.MMM...M.','..MMMMM..','...MMM...'),
    'partlycloudy': ('.Y..Y....','..OO.....','YOYYO.W..','.OYYOWWW.',
                     '..O.WWWWW','.Y.WWWWWW','..WWWWWWW','...GGGGG.'),
    'cloudy': ('.........','...GG....','..GGGWW..','.GGGWWWW.',
               'GGWWWWWWW','GWWWWWWWW','.WWWWWWW.','.........'),
    'fog': ('.........','.GGGG....','....WWWW.','.........',
            'GGGGGGG..','.........','..WWWWWWW','.........'),
    'rainy': SKY+('..B...B..','.B...B...','...B...B.'),
    'pouring': STORM+('.B.B.B.B.','B.B.B.B..','.B.B.B.B.'),
    'hail': STORM+('..I...I..','..I...I..','....I....'),
    'snowy': SKY+('..I...I..','.III.III.','..I...I..'),
    'snowy-rainy': SKY+('..I....B.','.III..B..','..I..B...'),
    'lightning': STORM[:4]+('..GGYYGG.','...YYY...','....Y....','...Y.....'),
    'lightning-rainy': STORM[:4]+('..GGYYGG.','.B.YYY.B.','B...Y.B..','...Y....B'),
    'windy': ('....II...','......I..','WWWWWW...','.......I.',
              '.WWWWWWWI','.......I.','WWWWW....','....I....'),
    'windy-variant': SKY+('.......I.','IIIIIIIII','.......I.'),
    'exceptional': ('....O....','...OOO...','..OO.OO..','..O.W.O..',
                    '.O..W..O.','.O.....O.','O...W...O','OOOOOOOOO'),
}
THERMOMETER = ('...WWW...','...W.W...','...WRW...','...WRW...',
               '...WRW...','..WRRRW..','..WRRRW..','...WWW...')
# Seven scanlines, three columns per character except the decimal point.
FONT = dict(zip('0123456789-.°C', (
    '7555557','2622227','7117447','7117117','5557111',
    '7447117','7447557','7111222','7557557','7557117',
    '0007000','0000011','7570000','3444443')))


def frame(condition, temperature):
    pixels = [0]*(W*H)
    for y,row in enumerate(ICONS.get(condition,THERMOMETER)):
        for x,token in enumerate(row):
            pixels[y*W+x] = COLORS.get(token,0)
    # Keep a gutter even for signed readings. The unit stays Celsius.
    text = temperature+'°C'
    if len(text)>6:
        text = temperature+'°'
    width = sum(2 if ch=='.' else 4 for ch in text)-1
    if width>22 or any(ch not in FONT for ch in text):
        raise ValueError('温度超出点阵范围')
    x = W-width
    for ch in text:
        size = 1 if ch=='.' else 3
        for y,row in enumerate(FONT[ch]):
            for dx in range(size):
                if int(row) & (1 << (size-1-dx)):
                    pixels[y*W+x+dx] = WHITE
        x += size+1
    return pixels, 5000
