"""Bounded, local activity history. Only fixed event codes reach disk."""
import json
import threading
import time
from collections import deque

EVENTS = {
    'refresh-icons': ('图库','已检查图标包'),
    'upgrade-icons': ('图库','图标包已升级'),
    'upgrade': ('市场','插件已升级'),
    'start': ('系统', '服务已启动'),
    'connect': ('连接', '连接设置已保存'),
    'buttons': ('设备', '实体按键设置已更新'),
    'key': ('设备', '已执行按键操作'),
    'cards': ('轮播', '轮播列表已更新'),
    'install': ('市场', '已安装插件'),
    'uninstall': ('市场', '已卸载插件'),
    'refresh': ('市场', '插件目录已刷新'),
    'upload': ('设备', '已上传提示音'),
    'show': ('设备', '手动画面已提交'),
    'cycle': ('轮播', '轮播画面已提交'),
    'push': ('HA', '事件画面已提交'),
    'stream': ('HA', '事件流已连接'),
    'directory': ('HA', '房间目录不可用，改用实体列表'),
    'matrix': ('设备', '读取屏幕连接状态'),
    'power': ('设备', '读取屏幕电源状态'),
    'data': ('数据', '刷新插件数据'),
    'fields': ('HA', '读取实体属性'),
    'request': ('系统', '处理管理请求'),
}


FAILURES = {
    'refresh-icons':'图标目录刷新失败', 'upgrade-icons':'图标包未升级', 'upgrade':'插件未升级',
    'connect':'连接未保存，请检查服务地址和权限',
    'buttons':'按键设置未保存', 'key':'按键操作未完成',
    'cards':'轮播列表未保存', 'install':'插件未安装', 'uninstall':'卸载未完成',
    'refresh':'在线目录刷新失败', 'upload':'提示音上传失败',
    'show':'手动显示未确认', 'cycle':'轮播下发未确认',
    'push':'事件下发未确认', 'stream':'事件流中断，请检查连接和权限',
    'matrix':'屏幕状态读取失败', 'power':'电源状态读取失败',
    'data':'插件数据刷新失败', 'fields':'读取实体属性失败',
    'request':'管理请求未完成',
}


class Journal:
    def __init__(self, path=None):
        self.lock = threading.Lock()
        self.rows = deque(maxlen=200)
        self.path = path
        if path:
            try:
                for line in path.read_text().splitlines()[-200:]:
                    try:
                        stamp, code, error = json.loads(line)
                        if type(stamp) is int and code in EVENTS and type(error) is bool:
                            self.rows.append((stamp, code, error))
                    except (TypeError, ValueError):
                        continue
            except (OSError, UnicodeError):
                pass

    def record(self, code, error=False):
        if code not in EVENTS:
            code = 'request'
        with self.lock:
            row = (int(time.time()), code, bool(error))
            self.rows.append(row)
            if not self.path:
                return
            try:
                if self.path.exists() and self.path.stat().st_size > 16384:
                    tmp = self.path.with_suffix('.tmp')
                    tmp.write_text(''.join(json.dumps(r)+'\n' for r in self.rows))
                    tmp.replace(self.path)
                else:
                    with self.path.open('a') as out:
                        out.write(json.dumps(row)+'\n')
            except OSError:
                self.path = None  # Keep the display available on a full volume.

    def recent(self, count=200):
        with self.lock:
            return [dict(time=t, group=EVENTS[k][0], message=FAILURES.get(k,EVENTS[k][1]) if e else EVENTS[k][1], error=e)
                    for t,k,e in list(self.rows)[-count:][::-1]]
