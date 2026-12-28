"""Fixed public catalogs. No user identifiers, endpoints or credentials in requests."""
import json
import os
import re
import threading
import time
from . import registry

ICON_URL = 'https://raw.githubusercontent.com/IgniteCollections/AwtrixCentre-Icons/main/catalog.json'
BASE_ICONS = '1.0.0'
INTERVAL = 12 * 3600


def version(text):
    registry.require(registry.matches(r'(0|[1-9][0-9]{0,8})(?:\.(0|[1-9][0-9]{0,8})){2}',text),
                     '无效的版本号')
    return tuple(map(int,text.split('.')))


def icon_pack(raw):
    registry.require(isinstance(raw,dict) and set(raw)=={'version','icons'})
    version(raw['version'])
    rows=raw['icons']
    registry.require(isinstance(rows,list) and 1<=len(rows)<=512)
    ids=set()
    for item in rows:
        registry.require(isinstance(item,dict) and set(item)=={'id','name','keywords','group','color','mask'})
        key=item['id']
        registry.require(registry.matches('[a-z][a-z0-9-]{0,47}',key) and key not in ids)
        ids.add(key)
        registry.require(item['group'] in ('设备','天气','生活','影音','数据','方向','其他'))
        registry.require(registry.matches(r'[^\x00-\x1f\x7f]{1,32}',item['name']))
        registry.require(registry.matches(r'[^\x00-\x1f\x7f]{1,160}',item['keywords']))
        registry.require(registry.matches('#[0-9a-fA-F]{6}',item['color']))
        registry.require(registry.matches('[0-9a-f]{144}',item['mask']))
        mask=bytes.fromhex(item['mask'])
        registry.require(not any(mask[8::9]) and max(mask)*max(bytes.fromhex(item['color'][1:]))>=32*255)
    return raw


def plugins(raw):
    result=registry.collection(raw)
    for p in result.values():
        version(p['version'])
    return result


def write(path, data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    os.replace(tmp,path)


class Store:
    def __init__(self):
        self.lock=threading.RLock()
        self.checking={k:threading.Lock() for k in ('plugins','icons')}
        self.remote={}
        self.active=None
        self.checks={}

    def restore(self,root):
        for kind in ('plugins','icons','installed-icons'):
            try:
                entry=json.loads((root/(kind+'.json')).read_text())
                if kind=='installed-icons':
                    self.active=icon_pack(entry)
                    continue
                stamp=int(entry['time'])
                self.remote[kind]=(plugins if kind=='plugins' else icon_pack)(entry['catalog'])
                self.checks[kind]=dict(time=stamp,ok=True)
            except (OSError,ValueError,KeyError,TypeError,RecursionError):
                continue

    def refresh(self,kind,root,fetch):
        url,parse=(registry.REMOTE,plugins) if kind=='plugins' else (ICON_URL,icon_pack)
        with self.checking[kind]:
            try:
                raw=json.loads(fetch(url,limit=524288))
                parsed=parse(raw)
                stamp=int(time.time())
                with self.lock:
                    write(root/(kind+'.json'),dict(time=stamp,catalog=raw))
                    self.remote[kind]=parsed
                    self.checks[kind]=dict(time=stamp,ok=True)
            except (OSError,ValueError,TypeError,RecursionError,OverflowError) as exc:
                with self.lock:
                    self.checks[kind]=dict(time=int(time.time()),ok=False)
                raise ValueError('在线目录暂不可用，已保留上次目录和已安装版本') from exc
        return dict(ok=True)

    def info(self):
        with self.lock:
            installed=(self.active or {}).get('version',BASE_ICONS)
            latest=self.remote.get('icons',{}).get('version',BASE_ICONS)
            return dict(checks=self.checks.copy(),installed=installed,latest=latest,
                        upgrade=version(latest)>version(installed))

    def upgrade_icons(self,root,expected):
        with self.lock:
            info=self.info()
            registry.require(info['upgrade'] and expected==info['latest'],'图标包版本已变化，请刷新')
            pack=self.remote['icons']
            write(root/'installed-icons.json',pack)
            self.active=pack
        return dict(ok=True)

    def monitor(self,root,fetch,record):
        while True:
            for kind in ('plugins','icons'):
                stamp=self.checks.get(kind,{}).get('time',0)
                if 0<=time.time()-stamp<INTERVAL:
                    continue
                event='refresh' if kind=='plugins' else 'refresh-icons'
                try:
                    self.refresh(kind,root,fetch)
                    record(event)
                except ValueError:
                    record(event,True)
            time.sleep(600)
