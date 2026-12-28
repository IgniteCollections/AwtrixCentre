import unittest
from unittest.mock import patch
from decimal import Decimal

import centre as c
from marketplace import stocks as s


class Stocks(unittest.TestCase):
    def test_symbols(self):
        self.assertEqual(s.symbols(['aapl','ASX:BHP','600519','000001','sz300750','BRK.B','600519.SS']),
                         ['AAPL','BHP.AX','600519.SH','000001.SZ','300750.SZ','BRK-B'])
        self.assertEqual(s.symbols(['US:MSFT','AU:CBA','sh688041','920001.BJ']),
                         ['MSFT','CBA.AX','688041.SH','920001.BJ'])

    def test_invalid(self):
        for bad in ([],['AAPL/../../'],['http://x'],['1234'],['ABC.HK'],['600519.SZ'],
                    ['000001.SH'], ['TSLA?x'], ['a'*120], [12], 'AAPL'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                s.symbols(bad)

    def test_percent(self):
        self.assertEqual(s.change(Decimal('102.125'),Decimal(100)),'+2.13%')
        self.assertEqual(s.change(Decimal('1.20'),Decimal('1.60')),'-25.00%')
        self.assertEqual(s.change(Decimal('11'),Decimal('11')),'0.00%')
        for bad in ['0','-1','NaN','Infinity']:
            with self.assertRaises(ValueError):
                s.change(Decimal(100),Decimal(bad))

    def test_rotation(self):
        cfg={'installed':{'stocks':c.CATALOG['stocks']}}
        card={'id':'x','plugin':'stocks','symbols':['AAPL','BHP.AX','000001.SZ']}
        def row(k):
            return {'text':k+' 1.00 +2.11%', 'symbol':k, 'until':float('inf')}
        with patch.object(c,'QUOTES',{'AAPL':row('AAPL'),'BHP.AX':{'error':'no quote'},'000001.SZ':row('000001.SZ')}),patch.object(c,'RESULTS',{}):
            self.assertEqual(c.stock_result(cfg,card)['symbol'],'AAPL')
            c.RESULTS['x']=row('AAPL')
            self.assertEqual(c.stock_result(cfg,card)['symbol'],'000001.SZ')
            c.RESULTS['x']=row('000001.SZ')
            self.assertEqual(c.stock_result(cfg,card)['symbol'],'AAPL')

    def test_card_isolation(self):
        cfg={'installed':{'stocks':c.CATALOG['stocks']}}
        card={'id':'x','plugin':'stocks','name':'Demo','enabled':True,'symbols':['aapl','AAPL']}
        self.assertEqual(c.validate(card,cfg)['symbols'],['AAPL'])
        with self.assertRaises(ValueError):
            c.validate(dict(card,symbols=[]),cfg)

    def test_prior_session_not_duplicate_or_month_baseline(self):
        result={'meta':{'symbol':'BHP.AX','currency':'AUD','regularMarketTime':1704171600,
                        'regularMarketPrice':51.25,'gmtoffset':39600,'chartPreviousClose':23},
                'timestamp':[1704085200,1704160000,1704171600],
                'indicators':{'quote':[{'close':[50.0000004,51.25,51.25]}]}}
        self.assertEqual(s.yahoo('BHP.AX',result)['text'],'BHP.AX 51.25 +2.50%')
        result['indicators']['quote'][0]['close'][0]=None
        with self.assertRaises(ValueError):
            s.yahoo('BHP.AX',result)
        with self.assertRaises(ValueError):
            s.yahoo('BHP',result)

    def test_cn_quote(self):
        fields=['v_bj920001="51','demo','920001','9.00','10.00']+['']*25+['20261228094500','']
        payload='~'.join(fields).encode()
        self.assertEqual(s.tencent('920001.BJ',payload)['text'],'920001.BJ 9.00 -10.00%')
        with self.assertRaises(ValueError):
            s.tencent('920002.BJ',payload)

    def test_unavailable(self):
        with self.assertRaises(ValueError):
            s.fetch('AAPL',lambda url:b'{"chart":{"result":null}}')


class FixedTicker(unittest.TestCase):
    def test_left_side_unchanged_across_scroll(self):
        from marketplace import ticker
        for symbol,price,change in [('AAPL','345.67','+0.95%'),('BHP.AX','58.66','-10.10%'),
                                    ('600519.SH','1529.14','0.00%'),('BRK-A','725123.00','+1.25%'),
                                    ('000001.SZ','12.05','-0.10%')]:
            quote=dict(symbol=symbol,price=price,change=change)
            frames=list(ticker.frames(quote))
            self.assertGreater(len(frames),20)
            left, split=ticker.symbol_pixels(symbol)
            for data, delay in frames:
                self.assertEqual(len(data),256)
                for y in range(8):
                    self.assertEqual(data[32*y:32*y+split],left[32*y:32*y+split])
            for (a,_),(b,_) in zip(frames,frames[1:]):
                for y in range(8):
                    self.assertEqual(a[y*32+split+1:y*32+32], b[y*32+split:y*32+31])
            self.assertEqual(sum(ms>=800 for _,ms in frames),4)
            self.assertIn(ticker.WHITE,frames[0][0])
            self.assertIn(ticker.RED if change.startswith('-') else ticker.GREEN
                          if change.startswith('+') else ticker.WHITE,frames[-1][0])
            draw=ticker.commands(quote)['draw']
            self.assertEqual(draw[-1],{'type':'exit'})
            self.assertEqual([d['type'] for d in draw[:-1]],['bmp','show','wait']*len(frames))

    def test_stock_uses_drawing_notification_once(self):
        item=dict(symbol='AAPL',price='345.67',change='+0.95%')
        with patch.object(c,'host',side_effect=[OSError(),b'ok']) as h:
            with self.assertRaises(OSError):
                c.show_stock({},item)
            h.assert_called_once()
            self.assertEqual(h.call_args.args[1],'notify')
            self.assertTrue(h.call_args.args[2]['drawing'])
            self.assertIsInstance(h.call_args.args[2]['data'],str)
