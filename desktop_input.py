"""Translate bounded pointer gestures and text to Windows INPUT records."""
import ctypes as c
import re
from commands import SHORT

class Mouse(c.Structure):
    _fields_ = [('x',c.c_long),('y',c.c_long),('data',c.c_ulong),
                ('flags',c.c_ulong),('time',c.c_ulong),('extra',c.c_size_t)]

class Keyboard(c.Structure):
    _fields_ = [('vk',c.c_ushort),('scan',c.c_ushort),('flags',c.c_ulong),
                ('time',c.c_ulong),('extra',c.c_size_t)]

class Payload(c.Union):
    _fields_ = [('mouse',Mouse),('key',Keyboard)]

class Input(c.Structure):
    _fields_ = [('kind',c.c_ulong),('payload',Payload)]

def records(value):
    def mouse(flags,x=0,y=0,data=0):
        return Input(0,Payload(mouse=Mouse(x,y,data,flags)))
    def keys(vk,scan,flags):
        return [Input(1,Payload(key=Keyboard(vk,scan,flags|release))) for release in (0,2)]
    if re.fullmatch(r'click:[0-9]{1,5},[0-9]{1,5}',value):
        x,y=map(int,value[6:].split(','))
        if max(x,y)<=65535:
            return [mouse(0x8001,x,y),mouse(2),mouse(4)]
        raise ValueError
    if value.startswith('shortcut:') and value[9:] in SHORT:
        name=value[9:]
        code=SHORT[name]
        if name in ('refresh','full screen','escape','tab','space'):
            return keys(code,0,0)
        modifier=18 if name=='switch window' else 17
        down,up=keys(modifier,0,0)
        return [down,*keys(ord(code) if isinstance(code,str) else code,0,0),up]
    if value in ('left','right'):
        down = 2 if value == 'left' else 8
        return [mouse(down),mouse(down*2)]
    if value in ('enter','backspace'):
        return keys(13 if value == 'enter' else 8,0,0)
    if re.fullmatch(r'move:-?[0-9]{1,3},-?[0-9]{1,3}',value):
        x,y = map(int,value[5:].split(','))
        if max(abs(x),abs(y)) <= 300:
            return [mouse(1,x,y)]
    if value in ('scroll:1','scroll:-1'):
        return [mouse(0x800,data=int(value[7:])*120)]
    if value.startswith('text:') and 0 < len(value[5:]) <= 120 and value[5:].isprintable():
        raw = value[5:].encode('utf-16-le')
        return [record for i in range(0,len(raw),2)
                for record in keys(0,raw[i]+256*raw[i+1],4)]
    raise ValueError

def send(events):
    batch = (Input*len(events))(*events)
    if c.windll.user32.SendInput(len(batch),batch,c.sizeof(Input)) != len(batch):
        raise OSError('Windows rejected input')
