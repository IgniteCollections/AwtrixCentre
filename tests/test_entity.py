import io
import json
import time
import unittest
from unittest.mock import patch
import centre as c
from marketplace import entity


class HA(unittest.TestCase):
    def setUp(self):
        self.card=dict(id='room',name='Room',entity='sensor.room',enabled=True,plugin='ha-entity',
                       push='below',trigger='20',cooldown=30,icon='temperature',color='#ff8800',
                       template='{value}C',sound=101,soundWhen='event')
        self.cfg=dict(ha='http://ha',cards=[self.card],token='fake')
        ctx=patch.multiple(c,CONFIG=self.cfg,PENDING={},PUSHED={},RESULTS={},HOLD_UNTIL=0,STATUS={})
        ctx.start()
        self.addCleanup(ctx.stop)

    def test_icons(self):
        for key in entity.ICONS:
            pixels,delay=entity.frames(key,'22.5C','#ff8800')[0]
            self.assertEqual(len(pixels),256)
            self.assertIn(c.ticker.rgb565('#ff8800'),pixels)
        self.assertEqual(entity.icon_name({'entity':'sensor.x'},{'attributes':{'device_class':'battery'}}),'battery')
        self.assertEqual(entity.frames('light','abc@home','#ffffff'),[])
        self.assertGreater(len(entity.frames('home','VERY LONG TEXT','#ff0000')),1)

    def test_rules(self):
        for kind,limit,values in [('below','20',('21','19','18')),('above','50',('50','51','55')),
                                  ('equals','on',('off','on','on'))]:
            rule=dict(push=kind,trigger=limit)
            self.assertTrue(entity.matches(rule,*values[:2]))
            self.assertFalse(entity.matches(rule,*values[1:]))
        self.assertFalse(entity.matches(dict(push='change'),'on','on'))

    def test_bad_input(self):
        for bad in [dict(trigger='NaN'),dict(cooldown=1),dict(push='event',trigger='a,b'),
                    dict(middle='toggle'),dict(entity='lock.door',middle='turn_on'),
                    dict(icon='invalid'),dict(color='#000001')]:
            with self.assertRaises(ValueError):
                c.validate(dict(self.card,**bad))

    def test_stream_to_host(self):
        state=lambda n:dict(state='ok',attributes={'battery':n})
        self.card.update(path='/battery')
        e=dict(event_type='state_changed',data=dict(entity_id='sensor.room',old_state=state(21),new_state=state(19)))
        raw=b'data: ping\n\ndata: '+json.dumps(e).encode()+b'\n\n'
        for parsed in entity.stream(io.BytesIO(raw)):
            c.receive_event(self.cfg,c.event_cards(self.cfg),parsed)
        with patch.object(c,'require_display'),patch.object(c,'host',return_value=b'ok') as host:
            c.deliver_event()
            body=host.call_args.args[2]
            self.assertEqual(body['soundfile'],101)
            self.assertTrue(body['drawing'])
            self.assertEqual(c.STATUS['pushCard'],'room')
            c.receive_event(self.cfg,[self.card],e)
            self.assertFalse(c.PENDING)
            c.send(self.cfg,self.card,c.RESULTS['room'],manual=True)
            self.assertNotIn('soundfile',host.call_args.args[2])

    def test_custom_event_scope(self):
        self.card.update(push='event',trigger='doorbell')
        for source in ('sensor.other',None):
            c.receive_event(self.cfg,[self.card],dict(event_type='doorbell',data={'entity_id':source}))
            self.assertFalse(c.PENDING)
        c.receive_event(self.cfg,[self.card],dict(event_type='doorbell',data={}))
        self.assertIn('room',c.PENDING)
        self.card['enabled']=False
        self.assertEqual(c.event_cards(self.cfg),[])

    def test_button_only_controls_configured_light_once(self):
        self.card.update(entity='light.room',middle='toggle',template='{value}',push='off')
        c.STATUS.update(last='room',sent=int(time.time()))
        with patch.object(c,'request',return_value=b'[]') as req,patch.object(c,'require_display'),patch.object(c,'ha',return_value={'state':'on'}),patch.object(c,'host',return_value=b'ok'):
            c.api('show',{'id':'room'})
            req.assert_not_called()
            with self.assertRaises(ValueError):
                c.api('key',dict(key='middle',target='other'))
            c.api('key',dict(key='middle',target='room'))
            req.assert_called_once_with('http://ha/api/services/light/toggle',{'entity_id':'light.room'},token='fake')
            c.STATUS['sent']-=100
            with self.assertRaises(ValueError):
                c.navigate(self.cfg,'middle')
            req.assert_called_once()


class Discovery(unittest.TestCase):
    def test_directory(self):
        with patch.object(c.discovery,'PAGE',1), patch.object(c,'request',side_effect=[
                b'[2,[["sensor.a","A","k","Kitchen","d","Device"]]]',
                b'[2,[["sensor.b","B",null,null,null,null]]]']), patch.object(
                    c,'CONFIG',dict(ha='http://ha',token='fake')):
            result=c.api('directory',{})
            self.assertTrue(result['grouped'])
            self.assertEqual(result['rows'][0]['label'],'Device')
            self.assertIsNone(result['rows'][1]['area'])

    def test_no_registry(self):
        with patch.object(c.discovery,'directory',side_effect=OSError), patch.object(
                c,'ha',return_value=[dict(entity_id='sensor.x',attributes={})]):
            self.assertEqual(c.api('directory',{}),dict(grouped=False,rows=[dict(id='sensor.x',name='')]))

    def test_format(self):
        state=dict(entity_id='sensor.a',state='22.65',attributes=dict(
            unit_of_measurement='°C',device_class='temperature',battery_level=93,friendly_name='Room'))
        with patch.object(c,'ha',return_value=state):
            styles=c.api('fields',dict(entity='sensor.a',suggest=True))['styles']
        self.assertEqual(styles[''],dict(unit='C',decimals=1,icon='temperature'))
        self.assertEqual(styles['/battery_level'],dict(unit='%',decimals=0,icon='battery'))
        self.assertEqual(styles['/friendly_name']['unit'],'')
        card=dict(id='room',name='Room',entity='sensor.a',enabled=True,plugin='ha-entity',
                  template='{value}',unit='C',decimals=1,icon='auto')
        cache={'sensor.a':state}
        self.assertEqual(c.render({},card,cache)['text'],'22.7C')
        custom=dict(card,unit='deg',decimals=2,icon='bell')
        result=c.render({},custom,cache)
        self.assertEqual((result['text'],result['icon']),('22.65deg','bell'))
        self.assertEqual(c.render({},dict(card,path='/battery_level',unit='%',decimals=0),cache)['icon'],'battery')
        with self.assertRaises(ValueError):
            c.validate(dict(card,unit='x'*13))

    def test_climate_attribute_uses_system_unit(self):
        state=dict(entity_id='climate.a',state='heat',attributes=dict(current_temperature=70))
        with patch.object(c,'ha',side_effect=[state,dict(unit_system=dict(temperature='°F'))]):
            styles=c.api('fields',dict(entity='climate.a',suggest=True))['styles']
        self.assertEqual(styles['/current_temperature'],dict(unit='F',icon='temperature',decimals=1))
        self.assertEqual(styles['']['unit'],'')


class SmartDevice(unittest.TestCase):
    def test_primary_before_diagnostics(self):
        rank=c.discovery.priority
        self.assertLess(rank('light.lamp',None,True),rank('sensor.power','power',True))
        self.assertLess(rank('sensor.t','temperature',True),rank('sensor.b','battery',True))
        self.assertLess(rank('sensor.h','humidity',True),rank('light.lamp',None,False))
        self.assertEqual(c.discovery.suggest(dict(entity_id='sensor.kitchen_humidity'))['icon'],'humidity')
        self.assertEqual(c.discovery.suggest(dict(entity_id='lock.front'))['icon'],'lock')

    def test_old_registry(self):
        old=dict(c.PLUGINS['ha-entity'],name='Old')
        self.assertEqual(c.installed({'installed':{'ha-entity':old}})['ha-entity']['name'],'HomeAssistant助手')
        self.assertNotIn('ha-entity',c.installed({'installed':{}}))

    def test_private_log(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'events.jsonl'
            log=c.journal.Journal(path)
            with patch.object(c,'LOG',log):
                with self.assertRaises(Exception):
                    c.api('fields',{'entity':'PRIVATE INPUT'})
                self.assertTrue(c.api('logs',{})['rows'][0]['error'])
            for _ in range(700):
                log.record('cycle')
            self.assertEqual(len(c.journal.Journal(path).recent()),200)
            self.assertLess(path.stat().st_size,17000)
            self.assertNotIn('PRIVATE',path.read_text())


class Battery(unittest.TestCase):
    def setUp(self):
        self.card=dict(id='bat',name='Battery',plugin='ha-entity',entity='sensor.energy',
                       enabled=True,icon='battery',socEntity='sensor.soc',batteryMode='both')
        self.cache={'sensor.energy':dict(state='29.7',attributes={'unit_of_measurement':'kWh'}),
                    'sensor.soc':dict(state='97',attributes={'unit_of_measurement':'%'})}

    def test_battery_ticker(self):
        for mode,text in [('both','29.7kWh  97%'),('capacity','29.7kWh'),('percent','97%')]:
            result=c.render({},c.validate(dict(self.card,batteryMode=mode),{}),self.cache)
            self.assertEqual(result['text'],text)
            frames=result['frames']
            self.assertGreater(len(frames),10)
            self.assertGreaterEqual(frames[-1][1],1000)
            for (a,_),(b,_) in zip(frames,frames[1:]):
                for y in range(0,256,32):
                    self.assertEqual(a[y:y+10],b[y:y+10])
                    self.assertEqual(a[y+11:y+32],b[y+10:y+31])
            self.assertEqual(len(c.ticker.commands(result)['draw']),len(frames)*3+1)

    def test_battery_sources(self):
        self.cache['sensor.energy']['state']='unavailable'
        self.assertEqual(c.render({},self.card,self.cache)['text'],'97%')
        self.cache['sensor.soc']['state']='101'
        with self.assertRaises(ValueError):
            c.render({},self.card,self.cache)
        with self.assertRaises(ValueError):
            c.validate(dict(self.card,socEntity='../secrets'),{})
        with self.assertRaises(ValueError):
            c.validate(dict(self.card,batteryMode='other'),{})
        self.cache['sensor.soc']['state']='0'
        with patch.object(c,'ha',side_effect=AssertionError):
            self.assertEqual(c.render({},dict(self.card,batteryMode='percent'),
                                     {'sensor.soc':self.cache['sensor.soc']})['text'],'0%')
