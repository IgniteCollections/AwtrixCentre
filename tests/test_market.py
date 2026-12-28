import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import centre as c
from marketplace import registry as m


class Market(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.card = {'id':'old','name':'old','plugin':'ha-entity','enabled':True,'entity':'sensor.x'}
        self.patch = patch.multiple(c, FILE=Path(tmp.name)/'settings.json', RESULTS={},
                                    CONFIG={'cards':[self.card], 'ha':'', 'host':'', 'interval':22})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.sample = dict(c.CATALOG['ha-humidity'], id='community-demo')

    def test_install_reload_uninstall(self):
        name = 'ha-humidity'
        c.api('install', {'id':name})
        self.assertIn(name, json.loads(c.FILE.read_text())['installed'])
        card = dict(self.card, id='new', plugin=name)
        c.api('cards', {'cards':[self.card,card]})
        with patch.object(c,'ha',return_value={'state':'45.1'}):
            self.assertEqual(c.render(c.CONFIG,card,{})['text'],'RH 45%')
        with self.assertRaises(ValueError):
            c.api('uninstall',{'id':name,'instances':[]})
        c.api('uninstall',{'id':name,'instances':['new']})
        self.assertEqual(c.CONFIG['cards'],[self.card])
        with self.assertRaises(ValueError):
            c.api('cards',{'cards':[card]})

    def test_import_and_collision(self):
        c.api('install',{'manifest':self.sample})
        with self.assertRaises(ValueError):
            c.api('install',{'manifest':self.sample})
        with self.assertRaises(ValueError):
            c.api('install',{'manifest':dict(self.sample,id='weather')})
        c.api('uninstall',{'id':'community-demo','instances':[]})
        self.assertNotIn('community-demo',c.CONFIG['installed'])

    def test_empty_selection_survives(self):
        for key in c.PLUGINS:
            c.api('uninstall',{'id':key,'instances':['old'] if key=='ha-entity' else []})
        self.assertEqual(c.installed(json.loads(c.FILE.read_text())),{})

    def test_strict(self):
        for change in [dict(apiVersion='next'),dict(script='anything'),dict(id='../file'),
                       dict(refreshSeconds=True),dict(maxAgeSeconds=30),dict(version='next'),
                       dict(source=dict(self.sample['source'],url='http://localhost')),
                       dict(display=dict(self.sample['display'],template='{value.__class__}'))]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                m.validate(dict(self.sample,**change))

    def test_remote_is_atomic_and_pinned(self):
        c.api('install',{'id':'ha-humidity'})
        before=copy.deepcopy(c.CONFIG)
        with patch.object(c,'request',return_value=b'[{}]'),self.assertRaises(ValueError):
            c.api('refresh',{})
        self.assertEqual(c.CONFIG,before)
        update=dict(self.sample,id='ha-humidity',version='1.0.0')
        with patch.object(c,'request',return_value=json.dumps([update]).encode()):
            c.api('refresh',{})
        self.assertEqual(c.CONFIG['installed']['ha-humidity']['version'],'0.1.0')

    def test_catalog(self):
        self.assertEqual(m.build(),json.loads((m.ROOT/'catalog.json').read_text()))

    def test_network_binding(self):
        item = dict(self.sample,source={'provider':'http.json','binding':'demo','pointer':'/values/0'})
        with self.assertRaises(ValueError):
            c.api('install',{'manifest':item})
        with patch.dict(c.HTTP_SOURCES, demo='https://example.org/data'):
            c.api('install',{'manifest':item})
            with patch.object(c,'request',return_value=b'{"values":[59]}') as fetch:
                card = dict(plugin=item['id'])
                self.assertEqual(c.render(c.CONFIG,card,{})['text'],'RH 59%')
                fetch.assert_called_once_with('https://example.org/data')
