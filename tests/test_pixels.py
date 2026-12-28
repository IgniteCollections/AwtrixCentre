import unittest
import centre as c


class PixelLayout(unittest.TestCase):
    def check_frames(self, frames):
        self.assertTrue(frames)
        for pixels, delay in frames:
            self.assertEqual(len(pixels),256)
            self.assertFalse(any(pixels[:32]+pixels[-32:]))
            self.assertTrue(any(pixels[32:-32]))
            self.assertGreater(delay,0)

    def test_plugins(self):
        for name in c.weather.ICONS:
            for value in ('22.5','-42.2'):
                self.check_frames(c.render({}, dict(plugin='weather',entity='weather.a'),
                    {'weather.a':dict(state=name,attributes=dict(temperature=value))})['frames'])
        for name in c.entity.ICONS:
            self.check_frames(c.entity.frames(name,'21.7C','#ffffff'))
        self.check_frames(list(c.entity.battery_frames(['29.7kWh','87%'],'#ffffff')))
        for symbol in ('BTC','ETH','SOL','LTC','XRP','DOGE','AAPL','600519.SH','BRK-A','ABCDEFGH'):
            self.check_frames(list(c.ticker.frames(dict(symbol=symbol,price='123.45',change='-3.2%',crypto=True))))

    def test_units(self):
        from marketplace import pixels as p
        ink=c.ticker.WHITE
        for suffix in ['°C','°F','%','kWh','W','$','hPa','kW','V','A']:
            self.check_frames(p.reading('22.5'+suffix,ink))
        for alias in ['C','°C','℃']:
            frames=c.entity.frames('temperature','22.5'+alias,'#ffffff')
            self.assertEqual(len(frames),1)
            buf=frames[0][0]
            self.assertEqual([buf[y*32+24:y*32+27] for y in (1,2,3)],
                             [[p.UNIT]*3,[p.UNIT,0,p.UNIT],[p.UNIT]*3])
            self.assertFalse(any(buf[27::32]))
            self.assertEqual(buf[32+31],p.UNIT)
        neg=c.weather.frames('sunny','-42.2')
        self.assertIn(ink,neg[0][0][10:32*7])
        self.assertEqual(neg[-1][0][63],p.UNIT)
        self.assertNotEqual(p.columns('°C',ink),p.columns('°F',ink))
        for code in range(32,127):
            self.assertTrue(p.columns(chr(code),ink))

    def test_no_icon_and_imported_icon(self):
        artwork=[0xffff]*72
        self.check_frames(c.entity.frames('custom','42%', '#ffffff',artwork))
        self.assertEqual(artwork,[0xffff]*72)
        card=dict(plugin='ha-entity',icon='none',entity='sensor.room',unit='°C')
        self.check_frames(c.render({},card,{'sensor.room':dict(state='23',attributes={})})['frames'])
        card=dict(plugin='ha-humidity',entity='sensor.room')
        self.check_frames(c.render(dict(installed=c.CATALOG),card,{'sensor.room':dict(state='54',attributes={})})['frames'])

    def test_equal_cap_height_and_baseline(self):
        from marketplace import pixels
        for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789khm':
            cols=pixels.columns(ch,123)
            self.assertEqual([y for y in range(8) if any(col[y] for col in cols)],list(range(1,7)),ch)
        for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789':
            self.assertEqual(len(pixels.columns(ch,123,compact=True)),3)
        for symbol in ('AAPL','600519.SH','ABCDEFGH','VW','AAAA','WWWWWWWW'):
            left,start=c.ticker.symbol_pixels(symbol)
            self.assertFalse(any(left[start-1::32]))
            for y in (1,6):
                self.assertTrue(any(left[y*32:y*32+start]))
        for buf,_ in c.ticker.frames(dict(symbol='AAPL',price='345.67',change='+0.95%')):
            for y in range(8):
                self.assertEqual(buf[y*32:y*32+16],c.ticker.symbol_pixels('AAPL')[0][y*32:y*32+16])
