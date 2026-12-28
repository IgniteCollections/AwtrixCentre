"""AwtrixCentre single-display runtime. No external Python packages."""
import json
import os
import re
import sys
import threading
import time
import urllib.request as http
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv('AC_DATA', '/data'))
FILE = DATA / 'settings.json'
LOCK = threading.RLock()
WAKE = threading.Event()
RESULTS = {}
STATUS = {'online': False, 'last': '', 'error': ''}
CONFIG = {}
# Python isolated mode excludes the application root from the import path.
sys.path.insert(0, str(ROOT))
from marketplace import updates, coins, discovery, icons, journal, entity, controls, registry, sounds, stocks, ticker, weather

LOG = journal.Journal()
NAV = threading.Lock()
PENDING = {}
PUSHED = {}
HOLD_UNTIL = 0

QUOTES = {}
COINS = {}
MARKETS = ('stocks', coins.ID)

STORE = updates.Store()
CATALOG = registry.collection(json.loads((registry.ROOT/'catalog.json').read_text()))
PLUGINS = {key: CATALOG[key] for key in registry.BUILTINS}
HTTP_SOURCES = json.loads(os.getenv('AC_HTTP_SOURCES','{}'))


def installed(cfg):
    # Legacy installations have no registry. An empty registry is intentional.
    items=cfg.get('installed',PLUGINS)
    return {**items, **{k:PLUGINS[k] for k in (coins.ID,'ha-entity') if k in items}}


def catalog(cfg):
    remote=STORE.remote.get('plugins',cfg.get('catalog',{}))
    available=CATALOG.copy()
    for key,item in remote.items():
        if key in PLUGINS or (key in CATALOG and item['source']!=CATALOG[key]['source']):
            continue
        if key not in CATALOG or updates.version(item['version'])>updates.version(CATALOG[key]['version']):
            available[key]=item
    return available


def upgradeable(cfg,current,available):
    # Do not replace manually imported plugins on a public ID collision.
    trusted=set(CATALOG)|set(cfg.get('subscriptions',[]))
    return {key:item['version'] for key,item in available.items()
            if key in trusted and key in current and key not in PLUGINS
            and item['source']==current[key]['source']
            and updates.version(item['version'])>updates.version(current[key]['version'])}


def market(cfg, action, data):
    current=installed(cfg).copy()
    available=catalog(cfg)
    if action=='market':
        return dict(available=available,bindings=list(HTTP_SOURCES),
                    upgrades=upgradeable(cfg,current,available),distribution=STORE.info())
    if action in ('refresh','refresh-icons'):
        return STORE.refresh('plugins' if action=='refresh' else 'icons',FILE.parent,request)
    if action=='upgrade-icons':
        return STORE.upgrade_icons(FILE.parent,data.get('version'))
    if action=='upgrade':
        key=data.get('id')
        versions=upgradeable(cfg,current,available)
        registry.require(key in versions and data.get('version')==versions[key],'没有兼容更新，请重新检查')
        item=available[key]
        if item['source']['provider']=='http.json' and key not in MARKETS:
            registry.require(item['source']['binding'] in HTTP_SOURCES,'管理员尚未授权该 HTTPS 数据源')
        current[key]=item
        new=dict(cfg,installed=current)
        for card in cfg['cards']:
            if card['plugin']==key:
                validate(card,new)
        save(cfg,new)
        return dict(ok=True)
    if action == 'install':
        if 'manifest' in data:
            item = registry.validate(data['manifest'])
            registry.require(item['id'] not in available,'此标识属于市场插件，请在目录中安装')
        else:
            item = available.get(data.get('id'))
            registry.require(item, '找不到此插件，请刷新目录')
        key = item['id']
        registry.require(key not in current,'已经安装该插件')
        registry.require(len(current)<128,'最多安装 128 个插件')
        src = item['source']
        if src['provider']=='http.json' and key not in ('btc-usd','stocks'):
            registry.require(src['binding'] in HTTP_SOURCES,'管理员尚未授权该 HTTPS 数据源')
        current[key] = item
        subscriptions=set(cfg.get('subscriptions',[]))
        if 'manifest' not in data:
            subscriptions.add(key)
        save(cfg,dict(cfg,installed=current,subscriptions=sorted(subscriptions)))
        return {'ok':True}
    key = data['id']
    registry.require(key in current,'插件未安装')
    affected = [c['id'] for c in cfg['cards'] if c['plugin']==key]
    registry.require(affected == data.get('instances'),'关联轮播项发生变化，请刷新后重试')
    del current[key]
    save(cfg,dict(cfg,installed=current,subscriptions=sorted(set(cfg.get('subscriptions',[]))-{key}),cards=[c for c in cfg['cards'] if c['plugin']!=key]))
    return {'ok':True}


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, body=None, token=None, limit=512000):
    headers = {'User-Agent':'AwtrixCentre/0.4'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body is not None:
        headers['Content-Type'] = 'application/json'
    req = http.Request(url, None if body is None else json.dumps(body).encode(), headers)
    with http.build_opener(http.ProxyHandler({}), NoRedirect).open(req, timeout=6) as res:
        raw = res.read(limit + 1)
        if len(raw) > limit:
            raise ValueError('响应过大')
    return raw


def origin(url):
    url = url.strip().rstrip('/')
    parts = urlsplit(url)
    if (parts.scheme not in ('http','https') or not parts.hostname or parts.username is not None
            or parts.path or parts.query or parts.fragment or not re.fullmatch(r'[A-Za-z0-9.\[\]:_-]+',parts.netloc)):
        raise ValueError('请填写完整的 HTTP 或 HTTPS 服务地址，不含路径')
    _ = parts.port
    return url


def token(cfg):
    if cfg.get('token'):
        return cfg['token']
    if cfg['ha'] == os.getenv('AC_HA_URL') and Path('/run/ha-token').is_file():
        return Path('/run/ha-token').read_text().strip()
    raise ValueError('请为此 HA 地址填写令牌')


def ha(cfg, path, limit=512000):
    return json.loads(request(cfg['ha'] + '/api/' + path, token=token(cfg), limit=limit))


def host(cfg, path, body):
    return request(cfg['host'] + '/api/v3/' + path, body)


class HostStateError(ValueError):
    pass


def basic(cfg, field):
    # Host 2045 sometimes replies HTTP 200 with a run of empty bodies.
    # Only extend the read budget for fast empty responses. Never replay notify.
    start=time.monotonic()
    empty=False
    for attempt,delay in enumerate((0, .2, .35, .4, .4, .4, .5, .5)):
        if attempt>=3 and (not empty or time.monotonic()-start+delay>3):
            break
        empty=False
        time.sleep(delay)
        try:
            raw=host(cfg,'basics',{'get':field})
            empty=not raw.strip()
            if empty:
                continue
            result=json.loads(raw)
            if isinstance(result,dict) and result:
                return result
        except (OSError,ValueError):
            pass
    LOG.record('matrix' if field=='matrixInfo' else 'power',True)
    raise HostStateError('Host 状态读取失败 · '+field)


def connected(cfg):
    devices = basic(cfg,'matrixInfo')
    return isinstance(devices,dict) and any(isinstance(d,dict) and
        str(d.get('connected')).lower() == 'true' for d in devices.values())


def pointer(data, path):
    if not path.startswith('/'):
        raise ValueError('属性路径须以 / 开头')
    for part in path[1:].split('/'):
        key = part.replace('~1','/').replace('~0','~')
        data = data[int(key)] if isinstance(data,list) and key.isdigit() else data[key]
    return data


def select(state, path):
    if state.get('state') in (None,'unknown','unavailable',''):
        raise ValueError('实体不可用')
    value = pointer(state['attributes'], path) if path else state['state']
    if isinstance(value,bool):
        return 'ON' if value else 'OFF'
    if not isinstance(value,(int,float,str)) or str(value).strip().lower() in ('','unknown','unavailable','none','null'):
        raise ValueError('请选择可显示的单值')
    return str(value).strip()


def format_value(value, decimals):
    if decimals is None:
        return value
    try:
        num = Decimal(value)
        if not num.is_finite():
            raise ValueError('数值无效')
        return str(num.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP))
    except InvalidOperation:
        raise ValueError('需要数值，请改用原文模式') from None


def validate(card, cfg=None):
    plugin = installed(CONFIG if cfg is None else cfg).get(card['plugin'])
    registry.require(plugin, '请先从市场安装该插件')
    if not re.fullmatch('[a-z0-9-]{1,40}',card['id']) or not 1 <= len(card['name'].strip()) <= 40:
        raise ValueError('请检查名称')
    track = card.get('sound',0)
    registry.require(type(track) is int and (track==0 or track in sounds.files(DATA)), '请重新选择音效')
    is_entity = card['plugin']=='ha-entity'
    modes = ('manual','always','event') if is_entity else ('manual','always')
    registry.require(card.get('soundWhen','manual') in modes, '请选择音效触发方式')
    actions = ('repeat','next') if card['plugin'] in MARKETS else ('repeat',)
    registry.require(is_entity or card.get('middle','repeat') in actions, '不支持该按键动作')
    registry.require(type(card.get('enabled')) is bool,'配置格式错误')
    if card['plugin'] in MARKETS:
        options = stocks.palette(card)
        settings=card.get('displayBySymbol',{})
        registry.require(isinstance(settings,dict) and len(settings)<=20,'请检查逐项显示设置')
        for symbol,mode in settings.items():
            registry.require(symbol in symbols_for(card) and mode in ('both','price','change'),'请检查代码和显示内容')
        overrides=card.get('styleBySymbol',{})
        registry.require(isinstance(overrides,dict) and len(overrides)<=20,'请检查逐项配色')
        for key,setting in overrides.items():
            registry.require(isinstance(setting,dict) and key in symbols_for(card)
                             and set(setting)<= {'priceColor','palette'},'请检查逐项配色')
            price=setting.get('priceColor','#ffffff')
            registry.require(isinstance(price,str) and re.fullmatch('#[a-fA-F0-9]{6}',price)
                             and ticker.rgb565(price) and setting.get('palette','') in ('','red-up','green-up'),
                             '请选择可见的价格颜色和有效涨跌配色')
        if options['palette']=='custom':
            pair = [ticker.rgb565(options[k]) for k in ('upColor','downColor')]
            if 0 in pair or pair[0]==pair[1]:
                raise ValueError('请选两种不同且在点阵上可见的颜色')
        if card['plugin']==coins.ID:
            registry.require(card.get('decimals') is None or (type(card['decimals']) is int and
                             0<=card['decimals']<=8), '小数位应在 0 到 8 之间')
            if options['palette']=='market':
                options['palette']='green-up'
            return dict(card,symbols=coins.symbols(card.get('symbols',['BTC'])),**options)
        return dict(card,symbols=stocks.symbols(card.get('symbols')),**options)
    if plugin['source']['provider']=='ha.state':
        if not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',card['entity']):
            raise ValueError('请选择一个实体')
        if card['plugin']=='weather' and not card['entity'].startswith('weather.'):
            raise ValueError('请选择 weather 实体')
    if is_entity:
        entity.validate(card,(CONFIG if cfg is None else cfg).get('customIcons'))
        if 'autoArt' in card:
            art=card['autoArt']
            registry.require(isinstance(art,dict) and set(art)=={'id','pixels'} and
                             isinstance(art['id'],str) and re.fullmatch('[a-z0-9-]{1,48}',art['id']),
                             '自动图标无效')
            icons.check(art['pixels'])
        if not isinstance(card.get('unit',''),str) or not re.fullmatch(r'[ -~°℃℉]{0,12}',card.get('unit','')):
            raise ValueError('单位最多 12 个英文字符或符号')
    tpl = card.get('template',plugin['display']['template'])
    if len(tpl)>64 or not re.fullmatch(r'[^{}]*\{value\}[^{}]*',tpl):
        raise ValueError('模板中需要一个 {value}')
    if card.get('decimals') not in (None,0,1,2,3,4,5,6):
        raise ValueError('小数位无效')
    if not isinstance(card.get('enabled'),bool) or not isinstance(card.get('aliases',{}),dict):
        raise ValueError('配置格式错误')
    return card


def render_battery(cfg, card, cache, plugin):
    mode = card['batteryMode']
    values = []
    sources = []
    if mode != 'percent':
        sources.append((card['entity'], 'kWh', 1))
    if mode != 'capacity':
        sources.append((card.get('socEntity') or card['entity'], '%', 0))
    for key, unit, places in sources:
        try:
            if key not in cache:
                cache[key] = ha(cfg, 'states/'+key)
            state = cache[key]
            raw = entity.number(select(state, ''))
            if state['attributes'].get('unit_of_measurement') != unit:
                raise ValueError('电池实体单位应为 '+unit)
            if not 0 <= raw <= (100 if unit=='%' else 99999):
                raise ValueError('电池读数超出范围')
            values.append(format_value(str(raw),places)+unit)
        except (OSError,KeyError,ValueError,TypeError):
            if mode != 'both':
                raise ValueError('请检查电池数据和单位 '+unit) from None
    if not values:
        raise ValueError('电池容量和百分比均不可用')
    color = card.get('color',plugin['display']['color'])
    now = int(time.time())
    return dict(text='  '.join(values), color=color, source=card['entity'], icon='battery',
                frames=list(entity.battery_frames(values,color)), updated=now,
                until=now+plugin['maxAgeSeconds'], next=now+plugin['refreshSeconds'])


def render(cfg, card, cache):
    plugin = installed(cfg)[card['plugin']]
    if card['plugin']=='ha-entity' and card.get('batteryMode'):
        return render_battery(cfg,card,cache,plugin)
    style = plugin['display']
    source = card.get('entity','')
    if card['plugin'] in MARKETS:
        return market_result(cfg,card)
    if plugin['source']['provider']=='http.json':
        src=plugin['source']
        binding=src['binding']
        url=HTTP_SOURCES.get(binding,'')
        registry.require(url.startswith('https://') and urlsplit(url).username is None,
                         '未授权的 HTTPS 数据源')
        key=('http',binding)
        if key not in cache:
            cache[key]=json.loads(request(url))
        raw=pointer(cache[key],src['pointer'])
        value=select({'state':raw},'')
        source=binding
    else:
        if source not in cache:
            cache[source]=ha(cfg,'states/'+source)
        state=cache[source]
        if card['plugin']=='weather':
            unit = state['attributes'].get('temperature_unit','°C')
            if unit not in ('°C','°F'):
                raise ValueError('温度单位未知')
            value=select(state,'/temperature')
            if unit=='°F':
                value=str((float(value)-32)*5/9)
        else:
            value=select(state,card.get('path',''))
    value=format_value(value,card.get('decimals',style.get('decimals')))
    extra = {}
    value=card.get('aliases',{}).get(value,value)
    if card['plugin']=='ha-entity':
        value += card.get('unit','')
    text=card.get('template',style['template']).replace('{value}',value)
    if card['plugin']=='weather':
        condition=select(state,'').lower()
        extra['frames']=weather.frames(condition,value)
        text=condition.upper().replace('-',' ')+' '+text if condition.isascii() else text
    text=' '.join(text.split())[:80]
    if not text or not re.fullmatch(r'[ -~°℃℉]+',text):
        raise ValueError('原屏不支持该字符，请设置英文映射')
    color=style['color']
    if card['plugin']=='ha-entity':
        color=card.get('color',color)
        name=entity.icon_name(card,state)
        if card.get('icon','auto')=='auto' and 'unit' in card and not card.get('autoArt'):
            name=discovery.suggest(state,card.get('path',''))['icon']
        if name!='none':
            pixels=cfg.get('customIcons',{}).get(name,{}).get('pixels')
            if card.get('icon','auto')=='auto' and card.get('autoArt'):
                name='auto-'+card['autoArt']['id']
                pixels=card['autoArt']['pixels']
            frames=entity.frames(name,text,color,pixels)
            if frames:
                extra.update(frames=frames,icon=name)
    if 'frames' not in extra:
        extra['frames']=entity.frames(None,text,color)
    now=time.time()
    return dict(text=text,color=color,source=source,updated=int(now),**extra,
                until=now+plugin['maxAgeSeconds'],next=now+plugin['refreshSeconds'])


def show_bitmap(cfg, result):
    # Host 2045 dispatches the legacy /draw handler with the wrong arity.
    # The notification path accepts a serialized drawing and schedules its exit.
    body=ticker.notification(result)
    if result.get('soundfile'):
        body['soundfile']=result['soundfile']
    raw=host(cfg,'notify',body)
    if b'error' in raw.lower() or b'false' in raw.lower():
        raise ValueError('Host 拒绝点阵卡片')


def notify(cfg,result):
    body=dict(data=result['text'],color=list(bytes.fromhex(result['color'][1:])),force=False,repeat=1)
    if result.get('soundfile'):
        body['soundfile']=result['soundfile']
    raw=host(cfg,'notify',body)
    if b'error' in raw.lower() or raw.strip().lower()==b'false':
        raise ValueError('Host 拒绝消息')


def fresh(result,now):
    return bool(result.get('text')) and result['until']>now


def require_display(cfg):
    if not connected(cfg):
        raise ValueError('屏幕未连接')
    power=basic(cfg,'powerState')
    if str(power.get('powerState')).lower()!='true':
        raise ValueError('屏幕电源已关闭')


def send(cfg,card,result,manual=False,pushed=False):
    if not fresh(result,time.time()):
        raise ValueError('等待有效数据')
    require_display(cfg)
    with LOCK:
        if cfg is not CONFIG:
            raise ValueError('设置已更新，请重试')
        outgoing=result
        mode=card.get('soundWhen','manual')
        if card.get('sound') and (mode=='always' or (manual and mode=='manual') or (pushed and mode=='event')):
            outgoing=dict(result,soundfile=card['sound'])
        if card['plugin'] in MARKETS or card['plugin']=='weather' or result.get('frames'):
            show_bitmap(cfg,outgoing)
            if card['plugin'] in MARKETS:
                RESULTS[card['id']]=result
        else:
            notify(cfg,outgoing)
        LOG.record('push' if pushed else 'show' if manual else 'cycle')
        STATUS.update(online=True,last=card['id'],error='',sent=int(time.time()))


def symbols_for(card):
    return card.get('symbols',['BTC']) if card['plugin']==coins.ID else card['symbols']


def quotes_for(kind):
    return COINS if kind==coins.ID else QUOTES


def market_result(cfg,card,replay=False):
    """Only acknowledged sends advance the per-card cursor. Keep stock and coin symbols separate."""
    kind=card['plugin']
    plugin=installed(cfg)[kind]
    keys=symbols_for(card)
    with LOCK:
        last=RESULTS.get(card['id'],{}).get('symbol')
        start=keys.index(last)+(0 if replay else 1) if last in keys else 0
        for key in keys[start:]+keys[:start]:
            item=quotes_for(kind).get(key,{})
            if not fresh(item,time.time()):
                continue
            style=plugin['display']
            result=dict(item,color=style['color'],**stocks.palette(card))
            if kind==coins.ID:
                amount=coins.format_price(key,item['raw'],card.get('decimals'))
                result.update(price=amount,text=f"{key} ${amount}  24h {item['change']}")
            else:
                result['text']=style['template'].replace('{value}',pointer(item,plugin['source']['pointer']))
            tweak=card.get('styleBySymbol',{}).get(key,{})
            if tweak.get('priceColor'):
                result['priceColor']=tweak['priceColor']
            if tweak.get('palette'):
                result['palette']=tweak['palette']
            mode=card.get('displayBySymbol',{}).get(key,'both')
            if mode!='both':
                result['displayMode']=mode
                result['text']=key+' '+(result['price'] if mode=='price' else result['change'])
            return result
    return {'error':'等待可用报价，请查看自选列表'}


def watchlist(cfg,kind='stocks'):
    return list(dict.fromkeys(symbol for c in cfg['cards']
                              if c['enabled'] and c['plugin']==kind for symbol in symbols_for(c)))


def refresh_market(kind):
    quotes=quotes_for(kind)
    provider=coins if kind==coins.ID else stocks
    while True:
        time.sleep(1)
        with LOCK:
            cfg=CONFIG
            keys=watchlist(cfg,kind)
            for key in list(quotes):
                if key not in keys:
                    del quotes[key]
            key=next((k for k in keys if quotes.get(k,{}).get('next',0)<=time.time()),None)
        if key is None:
            continue
        plugin=installed(cfg)[kind]
        try:
            item=provider.fetch(key,request)
        except Exception as exc:
            LOG.record('data',True)
            item={'error':str(exc) if type(exc) is ValueError else '行情源暂不可用'}
        now=time.time()
        until=now+plugin['maxAgeSeconds']
        if item.get('asOf'):
            until=min(until,item['asOf']+(360 if kind==coins.ID else 7*86400))
        with LOCK:
            if key in watchlist(CONFIG,kind):
                quotes[key]=dict(item,updated=int(now),until=until,next=now+plugin['refreshSeconds'])


def activate(cfg,card,replay=False):
    global HOLD_UNTIL
    with NAV:
        result=RESULTS.get(card['id'],{})
        if card['plugin'] in MARKETS:
            result=market_result(cfg,card,replay and card.get('middle','repeat')=='repeat')
            if not fresh(result,time.time()):
                raise ValueError(result['error'])
        elif card['plugin']=='ha-entity' and replay and card.get('middle','repeat')!='repeat':
            entity.validate(card,cfg.get("customIcons"))
            action=card['middle']
            if action in entity.ACTIONS:
                # Never infer a target from event data or issue a second toggle on timeout.
                domain=card['entity'].split('.')[0]
                with LOCK:
                    if cfg is not CONFIG or STATUS.get('last')!=card['id'] or not 0<=time.time()-STATUS.get('sent',0)<=30:
                        raise ValueError('请先重新显示要控制的实体')
                    require_display(cfg)
                    request(cfg['ha']+'/api/services/'+domain+'/'+action,
                            {'entity_id':card['entity']},token=token(cfg))
            result=render(cfg,card,{})
            with LOCK:
                if cfg is CONFIG:
                    RESULTS[card['id']]=result
        elif not fresh(result,time.time()):
            result=render(cfg,card,{})
        send(cfg,card,result,manual=True)
        HOLD_UNTIL=time.monotonic()+10


def navigate(cfg,key):
    card=controls.target(cfg['cards'],STATUS.get('last'),key)
    if not card:
        raise ValueError('没有可用的轮播项目')
    activate(cfg,card,replay=key=='middle')
    LOG.record('key')
    STATUS.update(lastKey=key,keyTime=int(time.time()))


def listen_buttons():
    while True:
        cfg=CONFIG
        if not cfg.get('buttons') or not cfg.get('host'):
            STATUS['buttons']='off'
            time.sleep(1)
            continue
        def press(key):
            try:
                navigate(cfg,key)
            except Exception as exc:
                STATUS['error']=str(exc) if type(exc) is ValueError else '按键操作未完成'
        try:
            STATUS['buttons']='connecting'
            controls.listen(urlsplit(cfg['host']).hostname,cfg.get('buttonPort',7001),
                            lambda: cfg is CONFIG,lambda: STATUS.update(buttons='listening'),press)
        except (OSError,ValueError):
            STATUS['buttons']='retry'
            time.sleep(8)


def event_cards(cfg):
    return [c for c in cfg.get('cards',[]) if c['enabled'] and c['plugin']=='ha-entity'
            and c.get('push','off')!='off']


def receive_event(cfg,cards,event):
    data=event['data']
    for card in cards:
        named=card['push']=='event'
        if event.get('event_type')!=(card['trigger'] if named else 'state_changed'):
            continue
        source=card['entity']
        # A custom event with no entity_id is a named, global trigger.
        if data.get('entity_id',source if named else None)!=source:
            continue
        try:
            state=None
            if not named:
                state=data['new_state']
                path=card.get('path','')
                if not entity.matches(card,select(data['old_state'],path),select(state,path)):
                    continue
            with LOCK:
                if cfg is not CONFIG:
                    return
                key=card['id']
                now=time.monotonic()
                if now-PUSHED.get(key,-86401)>=card.get('cooldown',60):
                    PENDING[key]=(cfg,card,state,now)
                    WAKE.set()
        except (ValueError,TypeError,KeyError,IndexError,AttributeError):
            continue


def listen_ha():
    while True:
        cfg=CONFIG
        cards=event_cards(cfg)
        if not cards or not cfg.get('ha'):
            STATUS['events']='off'
            time.sleep(1)
            continue
        try:
            kinds={c['trigger'] if c['push']=='event' else 'state_changed' for c in cards}
            url=cfg['ha']+'/api/stream?restrict='+','.join(sorted(kinds))
            req=http.Request(url,headers={'Authorization':'Bearer '+token(cfg),'Accept':'text/event-stream'})
            STATUS['events']='connecting'
            with http.build_opener(http.ProxyHandler({}),NoRedirect).open(req,timeout=65) as response:
                if response.headers.get_content_type()!='text/event-stream':
                    raise ValueError('事件流不可用')
                LOG.record('stream')
                STATUS['events']='live'
                for event in entity.stream(response,lambda:cfg is CONFIG):
                    if cfg is not CONFIG:
                        break
                    receive_event(cfg,cards,event)
        except Exception as exc:
            LOG.record('stream',True)
            STATUS['events']='denied' if getattr(exc,'code',0) in (401,403) else 'retry'
        if cfg is CONFIG:
            if STATUS['events']=='live':
                STATUS['events']='retry'
            time.sleep(5)


def deliver_event():
    global HOLD_UNTIL
    with LOCK:
        if not PENDING:
            return
        key=next(iter(PENDING))
        cfg,card,state,queued=PENDING.pop(key)
        if cfg is not CONFIG or time.monotonic()-queued>60:
            return
        PUSHED[key]=time.monotonic()
    try:
        result=render(cfg,card,{card['entity']:state} if state else {})
        with NAV:
            send(cfg,card,result,pushed=True)
            HOLD_UNTIL=time.monotonic()+8
            with LOCK:
                if cfg is CONFIG:
                    RESULTS[key]=result
                    STATUS.update(pushTime=int(time.time()),pushCard=key,pushError='')
    except Exception:
        LOG.record('push',True)
        STATUS['pushError']='推送未完成，请检查实体和屏幕状态'


def cycle():
    index=0
    deadline=check=0
    while True:
        WAKE.wait(1)
        WAKE.clear()
        deliver_event()
        cfg=CONFIG
        if not cfg.get('host'):
            continue
        cards=[c for c in cfg['cards'] if c['enabled']]
        cache={}
        for card in cards:
            if card['plugin'] in MARKETS:
                continue
            key=card['id']
            if RESULTS.get(key,{}).get('next',0)>time.time():
                continue
            try:
                result=render(cfg,card,cache)
            except Exception as exc:
                LOG.record('data',True)
                result={'error':str(exc) if type(exc) is ValueError else '读取失败，请检查数据源或属性',
                        'next':time.time()+60}
            with LOCK:
                if cfg is CONFIG:
                    RESULTS[key]=result
        if time.monotonic()>=check:
            try:
                online=connected(cfg)
            except Exception:
                online=False
            with LOCK:
                if cfg is CONFIG:
                    STATUS['online']=online
            check=time.monotonic()+25
        if time.monotonic()<deadline or not cards:
            continue
        slots = []
        for c in cards:
            count = 1
            if c['plugin'] in MARKETS:
                quotes=quotes_for(c['plugin'])
                count=sum(fresh(quotes.get(k,{}),time.time()) for k in symbols_for(c))
            slots.extend([c]*count)
        for _ in slots:
            card=slots[index%len(slots)]
            index+=1
            result=market_result(cfg,card) if card['plugin'] in MARKETS else RESULTS.get(card['id'],{})
            if fresh(result,time.time()):
                try:
                    with NAV:
                        if time.monotonic()>=HOLD_UNTIL:
                            send(cfg,card,result)
                except Exception as exc:
                    LOG.record('cycle',True)
                    STATUS['error']=str(exc) if type(exc) in (ValueError,HostStateError) else 'Host 未确认 · '+type(exc).__name__
                break
        deadline=time.monotonic()+cfg['interval']


def save(old,new):
    global CONFIG
    with LOCK:
        if old is not CONFIG:
            raise ValueError('设置已更新，请刷新页面')
        tmp=FILE.with_suffix('.tmp')
        tmp.write_text(json.dumps(new))
        tmp.replace(FILE)
        CONFIG=new
        PENDING.clear()
        PUSHED.clear()
        for field in ('pushError','pushCard','pushTime'):
            STATUS.pop(field,None)
        for key in list(RESULTS):
            if old.get('ha')!=new.get('ha') or old.get('token')!=new.get('token') or not any(
                    c['id']==key and c['enabled'] and c in old['cards'] and
                    installed(old).get(c['plugin'])==installed(new).get(c['plugin']) for c in new['cards']):
                RESULTS.pop(key,None)
        if STATUS['last'] not in RESULTS:
            STATUS.update(last='',error='')
        WAKE.set()


def fields(obj, base=''):
    if isinstance(obj,(dict,list)):
        entries=obj.items() if isinstance(obj,dict) else enumerate(obj)
        for k,v in entries:
            yield from fields(v,base+'/'+str(k).replace('~','~0').replace('/','~1'))
    else:
        yield base


LOGGED_ACTIONS = ('upgrade','upgrade-icons','refresh-icons','connect','cards','install','uninstall','refresh','buttons','upload')


def api(action,data):
    if action=='logs':
        return dict(rows=LOG.recent(), persistent=LOG.path is not None)
    try:
        result=handle_action(action,data)
    except Exception:
        LOG.record(action if action in LOGGED_ACTIONS+('show','key','fields') else 'request',True)
        raise
    if action in LOGGED_ACTIONS:
        LOG.record(action)
    return result


def handle_action(action,data):
    cfg=CONFIG
    if action=='artwork':
        return dict(pack=STORE.active)
    if action in ('install','uninstall','market','refresh','refresh-icons','upgrade','upgrade-icons'):
        return market(cfg, action, data)
    if action=='import-icons':
        updated,keys=icons.extend(cfg.get('customIcons',{}),data.get('items'))
        save(cfg,dict(cfg,customIcons=updated))
        return dict(keys=keys)
    if action=='remove-icon':
        key=data.get('key')
        current=cfg.get('customIcons',{})
        registry.require(key in current,'图标不存在')
        registry.require(not any(c.get('icon')==key for c in cfg['cards']),'请先更换使用该图标的轮播项')
        save(cfg,dict(cfg,customIcons={k:v for k,v in current.items() if k!=key}))
        return dict(ok=True)
    if action=='test-icon':
        pixels=icons.check(data.get('pixels'))
        # Only retry a missing state read. Never retry a dispatched notification.
        deadline=time.monotonic()+12
        for attempt in range(4):
            with NAV:
                if cfg is not CONFIG:
                    raise ValueError('设置已更新，请重试')
                try:
                    require_display(cfg)
                except HostStateError:
                    if attempt==3 or time.monotonic()>=deadline:
                        raise
                else:
                    show_bitmap(cfg,dict(frames=entity.frames(None,'88%', '#FFFFFF',pixels)))
                    return dict(ok=True)
            time.sleep(.5)
    if action=='inspect':
        registry.validate(data['manifest'])
        return {'ok':True}
    if action=='status':
        with LOCK:
            cfg=CONFIG
            results=dict(RESULTS)
            for card in cfg['cards']:
                if card['enabled'] and card['plugin'] in MARKETS:
                    key=card['id']
                    results[key]=market_result(cfg,card,replay=True)
                    if results[key].get('symbol'):
                        results[key]['frames']=list(ticker.frames(results[key]))
            custom=cfg.get('customIcons',{})
            return dict(distribution=STORE.info(),recent=LOG.recent(3),icons={**entity.PREVIEW,**{k:v['pixels'] for k,v in custom.items()}},
                        customNames={k:v['name'] for k,v in custom.items()},buttons=cfg.get('buttons',False),buttonPort=cfg.get('buttonPort',7001),
                        sounds=sounds.catalog(DATA),coinQuotes={k:COINS.get(k,{}) for k in watchlist(cfg,coins.ID)},
                        quotes={k:QUOTES.get(k,{}) for k in watchlist(cfg)},installed=installed(cfg),host=cfg['host'],ha=cfg['ha'],interval=cfg['interval'],cards=cfg['cards'],
                        results=results,status=dict(STATUS))
    if action=='connect':
        new=dict(cfg,host=origin(data['host']),ha=origin(data['ha']),interval=int(data['interval']))
        if not 15<=new['interval']<=3600:
            raise ValueError('间隔应为 15 至 3600 秒')
        if new['ha']!=cfg['ha']:
            new.pop('token',None)
        if data.get('token','').strip():
            new['token']=data['token'].strip()
        if not ha(new,'').get('message'):
            raise ValueError('HA 未响应')
        if not connected(new):
            raise ValueError('未连接 AWTRIX 2 屏幕')
        save(cfg,new)
        STATUS['online']=True
    elif action=='directory':
        try:
            rows=discovery.directory(lambda query: request(cfg['ha']+'/api/template',
                                      {'template':query},token=token(cfg)))
            return dict(rows=rows, grouped=True)
        except (OSError,ValueError,TypeError):
            LOG.record('directory',True)
            return dict(rows=api('entities',{}), grouped=False)
    elif action=='entities':
        return [{'id':s['entity_id'],'name':s['attributes'].get('friendly_name','')}
                for s in ha(cfg,'states',12582912)]
    elif action=='fields':
        if not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+',data['entity']):
            raise ValueError('请先选择实体')
        state=ha(cfg,'states/'+data['entity'])
        paths=list(fields(state['attributes']))[:1500]
        if data.get('suggest'):
            attrs=state['attributes']
            if (state['entity_id'].startswith(('climate.', 'water_heater.'))
                    and not attrs.get('temperature_unit')):
                try:
                    temp=ha(cfg,'config')['unit_system']['temperature']
                    state=dict(state,attributes=dict(attrs,temperature_unit=temp))
                except (OSError,ValueError,KeyError,TypeError):
                    pass  # Keep the field selectable without guessing a unit.
            hints=dict(kind=attrs.get('device_class'),name=attrs.get('friendly_name'),mdi=attrs.get('icon'))
            return dict(paths=paths, hints=hints, styles={p:discovery.suggest(state,p) for p in ['', *paths]})
        return paths
    elif action=='market-preview':
        kind=data.get('plugin')
        registry.require(kind in MARKETS,'请选择行情插件')
        symbol=(coins if kind==coins.ID else stocks).symbols([data.get('symbol')])[0]
        card=validate(dict(id='preview',name='preview',plugin=kind,enabled=True,symbols=[symbol],
                           decimals=data.get('decimals'),palette=data.get('palette','market'),
                           upColor=data.get('upColor'),downColor=data.get('downColor'),
                           styleBySymbol={symbol:data.get('style',{})},
                           displayBySymbol={symbol:data.get('mode','both')}),cfg)
        result=market_result(cfg,card)
        sample='symbol' not in result
        if sample:
            result=dict(symbol=symbol,crypto=kind==coins.ID,price='123.45',change='+1.23%',
                        displayMode=data.get('mode','both'),**stocks.palette(card))
            custom=card['styleBySymbol'][symbol]
            result.update({k:v for k,v in custom.items() if v})
        return dict(sample=sample,frames=list(ticker.frames(result)),price=result['price'],change=result['change'])
    elif action=='symbols':
        # Preview the same syntax as the scheduler, without fetching or storing quotes.
        kind, items = data.get('plugin'), data.get('symbols')
        selection = data.get('market','auto')
        registry.require(kind in MARKETS and selection in ('auto','US','AU','CN'), '请选择行情市场')
        registry.require(isinstance(items,list) and 0<len(items)<=256, '每次最多解析 256 个代码')
        results=[]
        for raw in items:
            try:
                registry.require(isinstance(raw,str) and len(raw)<=32, '代码过长')
                if kind==coins.ID:
                    symbol=coins.symbols([raw])[0]
                else:
                    if selection=='AU' and re.fullmatch('[a-zA-Z0-9]{2,6}',raw):
                        raw='AU:'+raw
                    symbol=stocks.normalize(raw)
                    venue='AU' if symbol.endswith('.AX') else 'CN' if symbol.endswith(('.SH','.SZ','.BJ')) else 'US'
                    registry.require(selection in ('auto',venue), '代码与所选市场不符')
                results.append(symbol)
            except ValueError:
                results.append(None)
        return results
    elif action=='cards':
        cards=[validate(c,cfg) for c in data['cards']]
        if len(cards)>40 or len({c['id'] for c in cards})!=len(cards):
            raise ValueError('最多 40 项，标识不可重复')
        all_symbols={k for c in cards if c['plugin']=='stocks' for k in c['symbols']}
        registry.require(len(all_symbols)<=stocks.LIMIT, '所有自选组合计最多 20 只股票')
        coin_symbols={k for c in cards if c['plugin']==coins.ID for k in c['symbols']}
        registry.require(len(coin_symbols)<=coins.LIMIT, '所有自选组合计最多 20 个币种')
        save(cfg,dict(cfg,cards=cards))
    elif action=='show':
        card=next(c for c in cfg['cards'] if c['id']==data['id'])
        activate(cfg,card)
    elif action=='key':
        if data['key']=='middle' and data.get('target')!=STATUS.get('last'):
            raise ValueError('轮播已切换，请确认当前卡片')
        navigate(cfg,data['key'])
    elif action=='buttons':
        port=data.get('port',7001)
        registry.require(type(port) is int and 1<=port<=65535 and type(data['enabled']) is bool,'按键端口无效')
        save(cfg,dict(cfg,buttons=data['enabled'],buttonPort=port))
    elif action=='upload':
        with LOCK:
            return {'id':sounds.upload(DATA,data.get('mp3'))}
    elif action in ('removeSound','playSound'):
        track=data['id']
        with LOCK:
            available=sounds.files(DATA)
            registry.require(type(track) is int and track in available,'音效不存在')
            if action=='removeSound':
                registry.require(track not in sounds.BUILTIN,'内置音效不可移除')
                registry.require(not any(c.get('sound')==track for c in CONFIG['cards']),'请先解除卡片对该音效的使用')
                available[track].unlink()
            else:
                require_display(cfg)
                raw=host(cfg,'basics',{'soundfile':track})
                if b'error' in raw.lower() or b'false' in raw.lower():
                    raise ValueError('设备拒绝音效')
    else:
        raise ValueError('未知请求')
    return {'ok':True}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def respond(self,status,body,mime='application/json'):
        if mime=='application/json':
            body=json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:7082','localhost:7082'):
            return self.respond(403,{})
        files={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/icon-import.js':('icon-import.js','text/javascript'),'/watchlist.js':('watchlist.js','text/javascript'),'/market.js':('market.js','text/javascript'),'/style.css':('style.css','text/css')}
        files.update({'/match.js':('match.js','text/javascript'),
                      '/library.js':('library.js','text/javascript'),
                      '/console.css':('console.css','text/css'),
                      '/open-iconic.svg':('open-iconic.svg','text/plain'),
                      '/open-iconic-LICENSE.txt':('open-iconic-LICENSE.txt','text/plain')})
        if self.path=='/sounds.zip':
            with LOCK:
                return self.respond(200,sounds.archive(DATA),'application/zip')
        if re.fullmatch(r'/sounds/0[0-9]{3}[.]mp3',self.path):
            with LOCK:
                path=sounds.files(DATA).get(int(self.path[8:12]))
                if path:
                    return self.respond(200,path.read_bytes(),'audio/mpeg')
        if self.path not in files:
            return self.respond(404,{})
        file,mime=files[self.path]
        self.respond(200,(ROOT/'web'/file).read_bytes(),mime)

    def do_POST(self):
        h=self.headers
        if (h.get('Host') not in ('127.0.0.1:7082','localhost:7082')
                or h.get('Origin')!='http://'+h['Host'] or h.get('Content-Type')!='application/json'
                or not self.path.startswith('/api/')):
            return self.respond(403,{})
        try:
            n=int(h['Content-Length'])
            if not 0<n<=(350000 if self.path=='/api/upload' else 65536):
                raise ValueError('请求大小超限')
            result=api(self.path[5:],json.loads(self.rfile.read(n)))
        except Exception as exc:
            msg='请检查服务地址、令牌、实体与网络'
            if type(exc) is ValueError and str(exc) and not str(exc).isascii():
                msg=str(exc)
            return self.respond(400,{'error':msg})
        self.respond(200,result)


if __name__=='__main__':
    os.umask(0o077)
    DATA.mkdir(exist_ok=True)
    LOG=journal.Journal(DATA/'activity.jsonl')
    LOG.record('start')
    CONFIG=json.loads(FILE.read_text()) if FILE.exists() else dict(
        host='',ha=os.getenv('AC_HA_URL',''),interval=22,cards=[])
    STORE.restore(DATA)
    if os.getenv('AC_AUTO_CHECK','1')!='0':
        threading.Thread(target=STORE.monitor,args=(DATA,request,LOG.record),daemon=True).start()
    server=ThreadingHTTPServer(('0.0.0.0',7082),Handler)
    threading.Thread(target=listen_ha,daemon=True).start()
    threading.Thread(target=listen_buttons,daemon=True).start()
    for kind in MARKETS:
        threading.Thread(target=refresh_market,args=(kind,),daemon=True).start()
    threading.Thread(target=cycle,daemon=True).start()
    server.serve_forever()
