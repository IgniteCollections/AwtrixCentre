import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import centre as c
from marketplace import updates


class Distribution(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        cfg=dict(cards=[],installed=c.PLUGINS.copy(),ha='',host='',interval=22)
        p=patch.multiple(c,STORE=updates.Store(),CONFIG=cfg,FILE=self.root/'settings.json',
                         RESULTS={},STATUS={'last':''},PENDING={},PUSHED={})
        p.start()
        self.addCleanup(p.stop)
        self.key='ha-humidity'
        self.new=dict(c.CATALOG[self.key],version='0.10.0',maxAgeSeconds=240)
        self.pack=dict(version='1.2.0',icons=[dict(id='sample',name='例子',group='其他',
            keywords='sample',color='#ffffff',mask='ff'+'00'*71)])

    def refresh(self,raw,kind='refresh'):
        with patch.object(c,'request',return_value=json.dumps(raw).encode()) as req:
            c.api(kind,{})
            self.assertEqual(req.call_args.kwargs,{'limit':524288})

    def test_upgrade_preserves_custom_cards_and_reload(self):
        c.api('install',dict(id=self.key))
        card=dict(id='kitchen',name='Kitchen',plugin=self.key,entity='sensor.demo',
                  enabled=False,path='',template='H {value}',decimals=2)
        c.api('cards',dict(cards=[card]))
        original=copy.deepcopy(c.CONFIG)
        self.refresh([self.new])
        self.assertEqual(c.CONFIG,original)
        self.assertEqual(c.api('market',{})['upgrades'],{self.key:'0.10.0'})
        with self.assertRaises(ValueError):
            c.api('upgrade',dict(id=self.key,version='0.9.0'))
        c.api('upgrade',dict(id=self.key,version='0.10.0'))
        original['installed'][self.key]=self.new
        self.assertEqual(json.loads(c.FILE.read_text()),original)
        self.refresh([dict(self.new,version='0.9.0')])
        self.assertFalse(c.api('market',{})['upgrades'])

    def test_source_change_and_local_collision(self):
        c.api('install',dict(id=self.key))
        local=dict(self.new,id='my-own')
        c.api('install',dict(manifest=local))
        self.refresh([dict(self.new,source=dict(provider='ha.state',binding='another')),
                      dict(local,version='3.0.0'),dict(c.PLUGINS['weather'],version='9.0.0')])
        self.assertFalse(c.api('market',{})['upgrades'])
        for key in (self.key,'my-own','weather'):
            with self.assertRaises(ValueError):
                c.api('upgrade',dict(id=key,version='3.0.0'))

    def test_offline_pack_and_rollback(self):
        c.api('import-icons',dict(items=[dict(name='Test',pixels=[65535]*72)]))
        before=copy.deepcopy(c.CONFIG)
        self.refresh(self.pack,'refresh-icons')
        self.assertIsNone(c.api('artwork',{})['pack'])
        c.api('upgrade-icons',dict(version='1.2.0'))
        self.assertEqual(before,c.CONFIG)
        self.refresh([self.new])
        with patch.object(c,'request',side_effect=OSError):
            for action in ('refresh','refresh-icons'):
                with self.assertRaises(ValueError):
                    c.api(action,{})
        restarted=updates.Store()
        restarted.restore(self.root)
        self.assertEqual(restarted.active,self.pack)
        self.assertEqual(restarted.remote['plugins'][self.key],self.new)
        with self.assertRaises(ValueError):
            self.refresh(dict(self.pack,version='1.3.0',icons=[]),'refresh-icons')
        self.assertEqual(c.STORE.active,self.pack)

    def test_no_active_content(self):
        for bad in (dict(script='alert()'),dict(color='#000000'),dict(mask='ff'*72),dict(id='../../test')):
            with self.assertRaises(ValueError):
                updates.icon_pack(dict(self.pack,icons=[dict(self.pack['icons'][0],**bad)]))

    def test_monitor_check_and_cooldown(self):
        store=updates.Store()
        def fetch(url,limit):
            return json.dumps(self.pack if url==updates.ICON_URL else [self.new])
        with patch.object(updates.time,'sleep',side_effect=InterruptedError),patch.object(c.LOG,'record') as log:
            for _ in range(2):
                with self.assertRaises(InterruptedError):
                    store.monitor(self.root,fetch,log)
            self.assertEqual(log.call_count,2)
        self.assertTrue(store.info()['upgrade'])
