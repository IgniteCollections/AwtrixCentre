import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import centre as c


class Editor(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ctx=patch.multiple(c,FILE=Path(tmp.name)/'settings.json',CONFIG=dict(cards=[],installed=c.CATALOG),
                           RESULTS={},COINS={},QUOTES={},PENDING={},PUSHED={},STATUS={'last':''})
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_icons(self):
        pixels=[0]*72
        pixels[10]=65535
        item=dict(name='太阳能',pixels=pixels)
        with patch.object(c,'host',side_effect=AssertionError):
            key,dup=c.api('import-icons',dict(items=[item,item]))['keys']
            self.assertEqual(key,dup)
        card=dict(id='one',plugin='ha-entity',entity='sensor.a',name='one',icon=key,enabled=True)
        c.api('cards',dict(cards=[card]))
        result=c.render(c.CONFIG,card,{'sensor.a':dict(state='12',attributes={})})
        self.assertEqual(result['frames'][0][0][33],65535)
        with self.assertRaises(ValueError):
            c.api('remove-icon',dict(key=key))
        c.api('cards',dict(cards=[]))
        c.api('remove-icon',dict(key=key))
        self.assertFalse(c.CONFIG['customIcons'])
        for bad in ([0]*72,[1]*72,[4]*71,[65536]*72,[True]*72,[-2]*72):
            with self.assertRaises(ValueError):
                c.api('import-icons',dict(items=[item,dict(name='bad',pixels=bad)]))
            self.assertFalse(c.CONFIG['customIcons'])

    def test_preview(self):
        with patch.object(c,'request',side_effect=AssertionError):
            for kind,key in [('stocks','AAPL'),('btc-usd','BTC')]:
                for mode in ('both','price','change'):
                    r=c.api('market-preview',dict(plugin=kind,symbol=key,mode=mode))
                    self.assertTrue(r['sample'])
                    self.assertGreater(len(r['frames']),5)
                    self.assertTrue(all(len(f[0])==256 for f in r['frames']))
            self.assertFalse(c.RESULTS)
            c.COINS['BTC']=dict(c.coins.quote('BTC',100,2,'test'),until=10**10)
            r=c.api('market-preview',dict(plugin='btc-usd',symbol='BTC',mode='change'))
            self.assertFalse(r['sample'])
            self.assertEqual(r['change'],'+2.00%')
            with self.assertRaises(ValueError):
                c.api('market-preview',dict(plugin='stocks',symbol='AAPL',mode='bad'))

    def test_individual_styles(self):
        import time
        for key in ['BTC','ETH']:
            c.COINS[key]=dict(c.coins.quote(key,100,2,'test'),until=time.time()+600)
        card=c.validate(dict(plugin='btc-usd',name='Coins',id='a',enabled=True,symbols=['BTC','ETH'],
                             styleBySymbol={'BTC':{'priceColor':'#00ffff','palette':'red-up'}},
                             displayBySymbol={'BTC':'price'}))
        result=c.market_result(c.CONFIG,card)
        self.assertEqual(result['palette'],'red-up')
        self.assertIn(c.ticker.rgb565('#00ffff'),list(c.ticker.frames(result))[-1][0])
        c.RESULTS['a']=result
        next_result=c.market_result(c.CONFIG,card)
        self.assertEqual(next_result['symbol'],'ETH')
        self.assertNotIn('priceColor',next_result)
        self.assertNotIn('displayMode',next_result)
        with self.assertRaises(ValueError):
            c.validate(dict(card,styleBySymbol={'BTC':{'priceColor':'#000000'}}))

    def test_icon_trial(self):
        pixels=c.entity.PREVIEW['solar']
        with patch.object(c,'host',return_value=b'ok') as host, patch.object(c,'require_display') as check:
            self.assertTrue(c.api('test-icon',dict(pixels=pixels))['ok'])
            check.assert_called_once_with(c.CONFIG)
            host.assert_called_once_with(c.CONFIG,'notify',c.ticker.notification(
                dict(frames=c.entity.frames('solar','88%','#FFFFFF'))))
            self.assertFalse(c.FILE.exists())
            host.reset_mock()
            check.side_effect=[c.HostStateError('读取失败'),None]
            with patch.object(c.time,'sleep'):
                self.assertTrue(c.api('test-icon',dict(pixels=pixels))['ok'])
            host.assert_called_once()
            host.reset_mock()
            check.side_effect=ValueError('屏幕电源已关闭')
            with self.assertRaises(ValueError):
                c.api('test-icon',dict(pixels=pixels))
            host.assert_not_called()

    def test_builtin_pixels(self):
        for name,pixels in c.entity.PREVIEW.items():
            with self.subTest(name=name):
                self.assertEqual(c.icons.check(pixels),pixels)
                self.assertTrue(all(len(row)==9 for row in c.entity.ICONS[name]))

    def test_auto_art(self):
        card=dict(id='r',plugin='ha-entity',entity='sensor.router',name='Router',
                  enabled=True,icon='auto',unit='',template='{value}',
                  autoArt=dict(id='wifi',pixels=c.entity.PREVIEW['wifi']))
        cache={'sensor.router':dict(state='45',attributes={},entity_id='sensor.router')}
        c.api('cards',dict(cards=[card]))
        saved=c.CONFIG['cards'][0]
        result=c.render(c.CONFIG,saved,cache)
        self.assertEqual(result['icon'],'auto-wifi')
        self.assertEqual(result['frames'],c.entity.frames('wifi','45',result['color']))
        self.assertFalse(c.CONFIG.get('customIcons'))
        self.assertEqual(c.render(c.CONFIG,dict(saved,icon='fan'),cache)['icon'],'fan')
        self.assertNotIn('frames',c.render(c.CONFIG,dict(saved,icon='none'),cache))
        for bad in [None,{},dict(id='wifi',pixels=[0]*72),dict(id='../x',pixels=[65535]*72)]:
            with self.assertRaises(ValueError):
                c.validate(dict(saved,autoArt=bad))
