import json
import unittest
from unittest.mock import patch
import centre as c
from marketplace import weather


class Weather(unittest.TestCase):
    def render(self, condition, temp=25, unit='°C'):
        state={'state':condition,'attributes':{'temperature':temp,'temperature_unit':unit}}
        return c.render({},dict(plugin='weather',entity='weather.home'),{'weather.home':state})

    def test_all_icons_distinct_and_bounded(self):
        icons=set()
        for key,rows in weather.ICONS.items():
            self.assertEqual([len(r) for r in rows],[9]*8)
            pixels,hold=self.render(key)['frames'][0]
            self.assertEqual((len(pixels),hold),(256,5000))
            self.assertFalse(any(pixels[9::32]))
            icons.add(tuple(pixels))
        self.assertEqual(len(icons),15)
        self.assertNotIn(tuple(self.render('hazy')['frames'][0][0]),icons)

    def test_temperature(self):
        self.assertEqual(self.render('sunny',77,'°F')['frames'],self.render('sunny')['frames'])
        for temp in (-42.2,-0.5,0,9.9,35.5):
            pixels,_=self.render('rainy',temp)['frames'][0]
            self.assertFalse(any(pixels[9::32]))
            self.assertTrue(any(pixels[10:32]))
        for condition in ('unknown','unavailable'):
            with self.assertRaises(ValueError):
                self.render(condition)

    def test_weather_is_bitmap_on_host(self):
        result=self.render('rainy')
        with patch.object(c,'STATUS',{}),patch.object(c,'connected',return_value=True),patch.object(c,'basic',return_value={'powerState':True}),patch.object(c,'host',return_value=b'ok') as host:
            c.send(c.CONFIG,dict(id='wx',plugin='weather'),result)
            _,path,body=host.call_args.args
            self.assertEqual(path,'notify')
            self.assertTrue(body['drawing'])
            actions=json.loads(body['data'])['draw']
            self.assertEqual([x['type'] for x in actions],['bmp','show','wait','exit'])
            self.assertEqual(actions[0]['data'],result['frames'][0][0])
