"""Static 9 x 8 RGB565 masks. Never store uploaded file contents or paths."""
import hashlib
import re


def check(pixels):
    if not isinstance(pixels,list) or len(pixels)!=72 or any(
            type(p) is not int or not 0<=p<=65535 for p in pixels):
        raise ValueError('需要 9 × 8 的 RGB565 点阵')
    if not any((p>>11)>=4 or (p>>5&63)>=8 or (p&31)>=4 for p in pixels):
        raise ValueError('图案全空或过暗，请改用亮色图标')
    return pixels


def extend(current, items):
    if not isinstance(items,list) or not 1<=len(items)<=32:
        raise ValueError('每批可导入 1 至 32 个图标')
    updated=dict(current)
    keys=[]
    for item in items:
        if not isinstance(item,dict) or not isinstance(item.get('name'),str):
            raise ValueError('图标名称无效')
        name=item['name'].strip()
        if not re.fullmatch(r'[^\x00-\x1f\x7f]{1,32}',name):
            raise ValueError('图标名称应为 1 至 32 个字符')
        pixels=check(item.get('pixels'))
        key='custom-'+hashlib.sha256(b''.join(p.to_bytes(2,'big') for p in pixels)).hexdigest()[:20]
        updated.setdefault(key,dict(name=name,pixels=pixels))
        keys.append(key)
    if len(updated)>128:
        raise ValueError('自定义图标最多 128 个，请先移除闲置图标')
    return updated,keys
