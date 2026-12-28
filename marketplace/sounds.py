"""Local, numbered DFPlayer effects. Never write to the device or change its volume."""
import base64
import io
import zipfile
from pathlib import Path

BUILTIN = {101:'轻点', 102:'水滴', 103:'双响'}
ROOT = Path(__file__).resolve().parent.parent/'web'/'sounds'
LIMIT = 256*1024


def files(data):
    result = {k:ROOT/f'{k:04}.mp3' for k in BUILTIN}
    for path in data.glob('0[12][0-9][0-9].mp3'):
        k = int(path.stem)
        if 104<=k<=119 and path.is_file() and not path.is_symlink():
            result[k] = path
    return result


def catalog(data):
    return [{'id':k,'name':BUILTIN.get(k,'自定义')} for k in sorted(files(data))]


def mp3(raw):
    # MPEG layer III, at least two consecutive audio frames following optional ID3v2.
    i = 0
    if raw.startswith(b'ID3'):
        if len(raw)<10 or any(b>127 for b in raw[6:10]):
            return False
        i = 10+sum(v << (7*(3-n)) for n,v in enumerate(raw[6:10]))
    count = 0
    while i+4<=len(raw):
        a,b,c,_ = raw[i:i+4]
        version, bitrate, rate = (b>>3)&3, c>>4, (c>>2)&3
        if a!=255 or b&0xe6!=0xe2 or version==1 or bitrate in (0,15) or rate==3:
            break
        high = version==3
        rates = (0,32,40,48,56,64,80,96,112,128,160,192,224,256,320) if high else (0,8,16,24,32,40,48,56,64,80,96,112,128,144,160)
        hz = (44100,48000,32000)[rate]//{3:1,2:2,0:4}[version]
        i += (144000 if high else 72000)*rates[bitrate]//hz + ((c>>1)&1)
        if i>len(raw):
            return False
        count += 1
    return count>=2 and (i==len(raw) or (len(raw)-i==128 and raw[i:i+3]==b'TAG'))


def upload(data, encoded):
    try:
        raw = base64.b64decode(encoded,validate=True)
    except (ValueError,TypeError):
        raise ValueError('无效音频') from None
    if len(raw)>LIMIT or not mp3(raw):
        raise ValueError('请选择不超过 256 KB 的 MP3 提示音')
    for k in range(104,120):
        try:
            with (data/f'{k:04}.mp3').open('xb') as f:
                f.write(raw)
            return k
        except FileExistsError:
            continue
    raise ValueError('自定义音效已满，请先移除不用的音效')


def archive(data):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,path in files(data).items():
            z.writestr(f'MP3/{k:04}.mp3', path.read_bytes())
    return buf.getvalue()
