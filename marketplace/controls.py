"""Read-only MQTT 3.1.1 subscriber for AWTRIX 2 controller events."""
import json
import secrets
import select
import socket
import time

TOPIC = b'matrixClient'
KEYS = ('left', 'middle', 'right')


def event(payload):
    try:
        data = json.loads(payload)
    except (ValueError, RecursionError):
        return None
    if data=={'type':'button','middle':'long'}:
        return 'menu'
    if isinstance(data, dict):
        for key in KEYS:
            if data == {'type':'button', key:'short'}:
                return key
    return None


def read(sock, n):
    buf = bytearray()
    while len(buf)<n:
        chunk = sock.recv(n-len(buf))
        if not chunk:
            raise ConnectionError()
        buf.extend(chunk)
    return bytes(buf)


def packet(sock):
    kind = read(sock,1)[0]
    length = read(sock,1)[0]
    if length & 128:
        length = (length & 127) + 128*read(sock,1)[0]
        if length>4096:
            raise ValueError('消息过长')
    return kind,read(sock,length)


def subscribe(sock):
    client = b'centre'+secrets.token_hex(6).encode()
    hello = b'\x00\x04MQTT\x04\x02\x00\x1e\x00'+bytes([len(client)])+client
    sock.sendall(bytes([16,len(hello)])+hello)
    if packet(sock)!=(32,b'\x00\x00'):
        raise ConnectionError('MQTT 连接失败')
    sub = b'\x00\x01\x00'+bytes([len(TOPIC)])+TOPIC+b'\x00'
    sock.sendall(bytes([130,len(sub)])+sub)
    if packet(sock)!=(144,b'\x00\x01\x00'):
        raise ConnectionError('未订阅按键')


def listen(host, port, active, ready, press):
    with socket.create_connection((host,port),timeout=5) as sock:
        subscribe(sock)
        ready()
        ping = time.monotonic()
        pending = False
        menu = False
        last = 0
        while active():
            if time.monotonic()-ping>=12:
                if pending:
                    raise TimeoutError()
                sock.sendall(b'\xc0\x00')
                pending = True
                ping = time.monotonic()
            if not select.select([sock],[],[],1)[0]:
                continue
            kind,data = packet(sock)
            if kind==208:
                pending = False
            # Only fresh non-retained QoS 0 publications on the exact topic.
            prefix = len(TOPIC).to_bytes(2,'big')+TOPIC
            if kind==48 and data.startswith(prefix):
                key = event(data[len(prefix):])
                if key=='menu':
                    menu = not menu
                elif key and not menu and active() and time.monotonic()-last>0.4:
                    last = time.monotonic()
                    press(key)
        sock.sendall(b'\xe0\x00')


def target(cards,last,key):
    active = [c for c in cards if c['enabled']]
    if not active or key not in KEYS:
        return None
    index = next((i for i,c in enumerate(active) if c['id']==last),None)
    if index is None:
        return active[-1 if key=='left' else 0]
    return active[(index+{'left':-1,'middle':0,'right':1}[key])%len(active)]
