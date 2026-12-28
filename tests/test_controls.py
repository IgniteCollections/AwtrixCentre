import base64
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch,MagicMock
import centre as c
from marketplace import controls as k,sounds as s


class Controls(unittest.TestCase):
    def test_buttons(self):
        for key in k.KEYS:
            self.assertEqual(k.event(json.dumps({'type':'button',key:'short'})),key)
        self.assertEqual(k.event(b'{"type":"button","middle":"long"}'),'menu')
        for bad in (b'bad',b'{"left":"short"}',b'{"type":"button","left":"long"}',
                    b'{"type":"button","left":"short","right":"short"}',b'{"type":"gesture"}'):
            self.assertIsNone(k.event(bad))

    def test_mqtt(self):
        sock=MagicMock()
        sock.__enter__.return_value=sock
        def packet(key,duration='short',kind=48):
            return kind,b'\x00\x0cmatrixClient'+json.dumps({'type':'button',key:duration}).encode()
        packets=iter([(32,b'\0\0'),(144,b'\0\1\0'),packet('left',kind=49),
                      packet('middle','long'),packet('left'),packet('middle','long'),packet('right')])
        seen=[]
        with patch.object(k.socket,'create_connection',return_value=sock),patch.object(k.select,'select',return_value=([sock],[],[])),patch.object(k,'packet',side_effect=packets):
            k.listen('example',7001,lambda:not seen,lambda:None,seen.append)
        self.assertEqual(seen,['right'])
        self.assertEqual([x.args[0][0] for x in sock.sendall.call_args_list],[16,130,224])

    def test_navigation(self):
        cards=[dict(id=x,enabled=x!='b') for x in 'abcd']
        for last,key,target in [('a','left','d'),('d','right','a'),('a','right','c'),('a','middle','a')]:
            self.assertEqual(k.target(cards,last,key)['id'],target)
        self.assertIsNone(k.target([],None,'right'))

    def test_stock_middle(self):
        card=dict(id='s',enabled=True,plugin='stocks',symbols=['AAPL','BHP.AX'])
        cfg=dict(cards=[card],installed={'stocks':c.CATALOG['stocks']})
        quotes={key:dict(symbol=key,text=key,until=float('inf')) for key in card['symbols']}
        with patch.object(c,'STATUS',{'last':'s'}),patch.object(c,'HOLD_UNTIL',0),patch.object(c,'QUOTES',quotes),patch.object(c,'RESULTS',{'s':quotes['AAPL']}),patch.object(c,'send') as send:
            c.navigate(cfg,'middle')
            self.assertEqual(send.call_args.args[2]['symbol'],'AAPL')
            card['middle']='next'
            c.navigate(cfg,'middle')
            self.assertEqual(send.call_args.args[2]['symbol'],'BHP.AX')

    def test_manual_only(self):
        cfg=dict(cards=[])
        with patch.object(c,'CONFIG',cfg),patch.object(c,'STATUS',{}),patch.object(c,'host',return_value=b'ok') as host,patch.object(c,'require_display'):
            for plugin in ('weather','ha-entity'):
                card=dict(id='demo',plugin=plugin,sound=101)
                result=dict(text='value',color='#ffffff',frames=[([0]*256,5000)],until=float('inf'))
                c.send(cfg,card,result)
                self.assertNotIn('soundfile',host.call_args.args[2])
                c.send(cfg,card,result,manual=True)
                self.assertEqual(host.call_args.args[2]['soundfile'],101)
                self.assertNotIn('soundfile',result)
            c.api('playSound',{'id':103})
            host.assert_called_with(cfg,'basics',{'soundfile':103})

    def test_library(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c,'DATA',Path(tmp)),patch.object(c,'CONFIG',{'cards':[]}):
            for f in s.files(c.DATA).values():
                self.assertTrue(s.mp3(f.read_bytes()))
            with self.assertRaises(ValueError):
                c.api('upload',{'mp3':'AAAA'})
            encoded=base64.b64encode(s.files(c.DATA)[101].read_bytes()).decode()
            self.assertEqual(c.api('upload',{'mp3':encoded}),{'id':104})
            with zipfile.ZipFile(io.BytesIO(s.archive(c.DATA))) as z:
                self.assertEqual(len(z.namelist()),4)
                self.assertEqual(z.read('MP3/0104.mp3'),base64.b64decode(encoded))
            c.CONFIG['cards']=[dict(sound=104)]
            with self.assertRaises(ValueError):
                c.api('removeSound',{'id':104})
            c.CONFIG['cards']=[]
            c.api('removeSound',{'id':104})
            self.assertNotIn(104,s.files(c.DATA))
