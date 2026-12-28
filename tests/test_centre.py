import unittest
from unittest.mock import patch
import centre as c


class Cards(unittest.TestCase):
    def test_any_domain(self):
        state = {'state':'on','attributes':{'items':[{'title':'news'}], 'enabled':False}}
        self.assertEqual(c.select(state, ''), 'on')
        self.assertEqual(c.select(state, '/items/0/title'), 'news')
        self.assertEqual(c.select(state, '/enabled'), 'OFF')
        for bad in ['unknown','unavailable','',None,{},[]]:
            with self.assertRaises(ValueError):
                c.select({'state':bad}, '')

    def test_value(self):
        self.assertEqual(c.format_value('0',1),'0.0')
        self.assertEqual(c.format_value('21.45',1),'21.5')
        self.assertEqual(c.format_value('playing',None),'playing')
        with self.assertRaises(ValueError):
            c.format_value('NaN',2)

    def test_token_scope(self):
        with self.assertRaises(ValueError):
            c.origin('http://anything@other.test')
        with self.assertRaises(ValueError):
            c.origin('https://other.test/path')

    def test_expiry(self):
        self.assertFalse(c.fresh({'text':'price','until':1},2))
        self.assertFalse(c.fresh({'error':'offline','until':10},2))

    def test_notification(self):
        with patch.object(c,'host') as send:
            c.notify({}, {'text':'IN 21.4C','color':'#56CFFF'})
            body=send.call_args.args[2]
            self.assertEqual(body['color'],[86,207,255])
            self.assertFalse(body['force'])
            self.assertEqual(body['data'],'IN 21.4C')

    def test_retry_reads_only(self):
        with patch.object(c,'host',side_effect=[b'',b'{"powerState":true}']) as send:
            self.assertTrue(c.basic({},'powerState')['powerState'])
            self.assertEqual(send.call_count,2)

    def test_consecutive_empty_reads_before_each_valid_state(self):
        replies=[b'']*5+[b'{"screen":{"connected":"true"}}']+[b'']*5+[b'{"powerState":true}']
        with patch.object(c.time,'sleep'), patch.object(c,'host',side_effect=replies) as host:
            c.require_display({})
            self.assertEqual([call.args[2]['get'] for call in host.call_args_list],
                             ['matrixInfo']*6+['powerState']*6)

    def test_failed_reads_stop_before_notify(self):
        for response,limit in [(b'',8),(TimeoutError(),3)]:
            with patch.object(c.time,'sleep'), patch.object(c,'host',side_effect=[response]*limit) as host:
                with self.assertRaises(c.HostStateError):
                    c.send(c.CONFIG,{'id':'demo'},{'text':'test','until':float('inf')})
                self.assertEqual([call.args[1] for call in host.call_args_list],['basics']*limit)

    def test_real_manifest_path(self):
        a={'id':'a','name':'A','plugin':'ha-entity','entity':'media_player.test',
           'path':'/nested/0/title','template':'Now {value}','enabled':True}
        state={'state':'playing','attributes':{'nested':[{'title':'NEWS'}]}}
        with patch.object(c,'ha',return_value=state) as read:
            cache={}
            self.assertEqual(c.render({},c.validate(a),cache)['text'],'Now NEWS')
            a.update(path='',aliases={'playing':'ON'})
            self.assertEqual(c.render({},a,cache)['text'],'Now ON')
            read.assert_called_once_with({},'states/media_player.test')

    def test_weather_and_price(self):
        with patch.object(c,'ha',return_value={'state':'sunny','attributes':{'temperature':77,'temperature_unit':'°F'}}):
            self.assertEqual(c.render({},dict(plugin='weather',entity='weather.home'),{})['text'],'SUNNY 25.0C')
        with patch.object(c,'COINS',{'BTC':dict(c.coins.quote('BTC','123.75',2,'test'),until=float('inf'))}):
            self.assertEqual(c.render({},dict(id='btc',plugin='btc-usd'),{})['text'],'BTC $124  24h +2.00%')

    def test_token_not_forwarded(self):
        with patch.dict(c.os.environ,AC_HA_URL='http://primary'):
            with self.assertRaises(ValueError):
                c.token({'ha':'http://different'})

    def test_power_off(self):
        with patch.object(c,'connected',return_value=True), patch.object(c,'basic',return_value={'powerState':False}), patch.object(c,'notify') as emit:
            with self.assertRaises(ValueError):
                c.send(c.CONFIG,{'id':'demo'},{'text':'test','until':float('inf')})
            emit.assert_not_called()
