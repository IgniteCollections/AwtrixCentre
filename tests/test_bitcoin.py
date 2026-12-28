import json
import unittest
from unittest.mock import patch
import centre as c
from marketplace import ticker as t


class Bitcoin(unittest.TestCase):
    def test_fixed_icon_complete_price(self):
        for value in ('48254','102543','123456.78','9.20','0'):
            seq=list(t.bitcoin_frames(value))
            price=t.strip(value,t.WHITE)
            self.assertGreater(len(seq),1)
            self.assertGreaterEqual(seq[-1][1],1200)
            rows=seq[0][0]
            self.assertIn(t.rgb565('#F7931A'),rows)
            for i,(buf,ms) in enumerate(seq):
                self.assertEqual(len(buf),256)
                for y in range(8):
                    j=y*32
                    self.assertEqual(buf[j:j+8],rows[j:j+8])
                    self.assertEqual(buf[j+7],0)
                    if i:
                        self.assertEqual(buf[j+8:j+31],seq[i-1][0][j+9:j+32])
            entered=[rows[x::32] for x in range(28,32)]+[buf[31::32] for buf,_ in seq[1:]]
            self.assertEqual(entered[:len(price)],price)
            if len(value)==5:
                self.assertEqual([seq[-1][0][x::32] for x in range(8,32)],price)

    def test_host_and_preview_share_frames(self):
        item=dict(plugin='btc-usd',id='btc',enabled=True,sound=101)
        with patch.object(c,'price',return_value=('48254.32','test')),patch.object(c,'require_display'),patch.object(c,'STATUS',{}),patch.object(c,'host',return_value=b'ok') as host:
            result=c.render(c.CONFIG,item,{})
            self.assertEqual(result['text'],'BTC $48254')
            self.assertEqual(result['frames'],list(t.bitcoin_frames('48254')))
            c.send(c.CONFIG,item,result,manual=True)
            _,route,body=host.call_args.args
            self.assertEqual(route,'notify')
            self.assertEqual(body['soundfile'],101)
            self.assertTrue(body['drawing'])
            actions=json.loads(body['data'])['draw']
            self.assertEqual([a['data'] for a in actions if a['type']=='bmp'],[frame for frame,_ in result['frames']])
            self.assertEqual(actions[-1],{'type':'exit'})

    def test_bad_values(self):
        for v in ('','NaN','1.2.3','0'*19):
            with self.assertRaises(ValueError):
                list(t.bitcoin_frames(v))
