import json
import time
import unittest
from unittest.mock import patch
import centre as c
from marketplace import coins, ticker as t, registry


class Currency(unittest.TestCase):
    def setUp(self):
        self.card=dict(id='btc',plugin=coins.ID,enabled=True,name='数字货币行情')
        self.cfg=dict(cards=[self.card],host='',ha='',interval=22)
        self.data={k:dict(coins.quote(k,p,d,'fixture'),until=time.time()+360) for k,p,d in [
            ('BTC','48254.32','1.356'),('ETH','3456.78','-2.94'),('SOL','142.00',0)]}
        ctx=patch.multiple(c,CONFIG=self.cfg,COINS=self.data,STATUS={},RESULTS={})
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_catalog_and_legacy_card(self):
        self.assertEqual(registry.collection(registry.build()),c.CATALOG)
        self.assertEqual(c.validate(self.card)['symbols'],['BTC'])
        self.assertEqual(c.watchlist(self.cfg,coins.ID),['BTC'])
        self.assertEqual(c.api('status',{})['results']['btc']['text'],'BTC $48254  24h +1.36%')
        self.assertEqual(coins.symbols(['btc','ETH','BTC','sol']),['BTC','ETH','SOL'])
        for items in [[],['BTC/USD'],['..'],['a'*9],[None],['A'+str(i) for i in range(21)]]:
            with self.assertRaises(ValueError):
                coins.symbols(items)

    def test_fixed_icons_price_and_change(self):
        icons=set()
        for key,q in self.data.items():
            seq=list(t.frames(q))
            mark,split=t.coin_pixels(key)
            icons.add(tuple(mark))
            self.assertEqual(split,8)
            for i,(buf,ms) in enumerate(seq):
                self.assertEqual(len(buf),256)
                for y in range(8):
                    j=y*32
                    self.assertEqual(buf[j:j+8],mark[j:j+8])
                    if i:
                        self.assertEqual(buf[j+8:j+31],seq[i-1][0][j+9:j+32])
            entered=[seq[0][0][x::32] for x in range(28,32)]+[buf[31::32] for buf,_ in seq[1:]]
            price=t.strip(q['price'],t.WHITE)
            change=t.strip(q['change'],t.change_ink(q))
            self.assertEqual(entered[:len(price)],price)
            start=max(24,len(price))+6
            self.assertEqual(entered[start:start+len(change)],change)
            self.assertGreaterEqual(seq[-1][1],1000)
            if key=='BTC':
                self.assertIn(t.rgb565('#F7931A'),mark)
                self.assertEqual([seq[20][0][x::32] for x in range(8,32)],price)
        self.assertEqual(len(icons),3)
        self.assertEqual(t.coin_pixels('SHIB'),t.symbol_pixels('SHIB'))

    def test_precision_and_invalid_values(self):
        self.assertEqual(coins.format_price('SHIB','0.0000075283'),'0.000007528')
        self.assertEqual(coins.format_price('BTC','102543.81'),'102544')
        self.assertEqual(coins.format_price('ETH','3456.7',2),'3456.70')
        self.assertEqual(coins.format_price('DOGE','0.0123',0),'0.01')
        for val in (0,-1,'NaN','Infinity','0.0000000000001'):
            with self.assertRaises(ValueError):
                coins.quote('BTC',val,1,'test')
        with self.assertRaises(ValueError):
            coins.quote('BTC',1,1,'test',time.time()-400)

    def test_rolling_change_and_fallback(self):
        data=dict(product_id='ETH-USD',price='125',price_percentage_change_24h='-1.005')
        q=coins.fetch('ETH',lambda _:json.dumps(data))
        self.assertEqual(q['change'],'-1.01%')
        replies=iter([data,{'last':'1','percent_change_24':'2','timestamp':10},
                      {'last':'105','open':'100','volume':'3'}])
        q=coins.fetch('SOL',lambda _:json.dumps(next(replies)))
        self.assertEqual(q['change'],'+5.00%')
        self.assertEqual(q['price'],'105.00')
        with self.assertRaises(ValueError):
            coins.fetch('BAD',lambda _:b'{}')

    def test_rotation_skip_replay_and_isolation(self):
        self.card.update(symbols=['BTC','ETH','SOL'],palette='red-up',sound=101)
        self.data['ETH']['until']=0
        with patch.object(c,'require_display'),patch.object(c,'host',return_value=b'ok') as host:
            with patch.object(c,'host',side_effect=OSError()):
                with self.assertRaises(OSError):
                    c.api('show',{'id':'btc'})
            self.assertFalse(c.RESULTS)
            for expected in ('BTC','SOL','BTC'):
                c.api('show',{'id':'btc'})
                result=c.api('status',{})['results']['btc']
                self.assertEqual(result['symbol'],expected)
                self.assertEqual(c.market_result(self.cfg,self.card,True)['symbol'],expected)
                _,path,body=host.call_args.args
                self.assertEqual(path,'notify')
                self.assertEqual(body['soundfile'],101)
                commands=json.loads(body['data'])['draw']
                self.assertEqual([a['data'] for a in commands if a['type']=='bmp'],[f for f,_ in result['frames']])
                self.assertEqual(commands[-1],{'type':'exit'})
            self.assertIn(t.RED,result['frames'][-1][0])
            self.assertNotIn('palette',self.data['BTC'])
            self.card.update(palette='custom',upColor='#cc77ff',downColor='#123456')
            self.assertIn(t.rgb565('#cc77ff'),c.api('status',{})['results']['btc']['frames'][-1][0])
