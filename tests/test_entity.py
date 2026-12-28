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
