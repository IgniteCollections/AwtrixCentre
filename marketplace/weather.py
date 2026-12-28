"""32×8 weather tile. The condition occupies the first nine columns."""
from .ticker import WHITE
from . import pixels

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
def frames(condition, temperature):
    rows=ICONS.get(condition,THERMOMETER)
    artwork=[COLORS.get(ch,0) for row in rows for ch in row]
    return pixels.reading(temperature+'°C',WHITE,artwork)
