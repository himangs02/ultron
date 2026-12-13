from host import Remote, LOCAL, APPS, KEYS
import http.client, threading, json, time
calls = []
with Remote(execute=calls.append,port=0) as s:
    threading.Thread(target=s.serve_forever,daemon=True).start()
    def request(path,value='',code=200,token='',origin=s.origin):
        conn=http.client.HTTPConnection(*s.server_address,timeout=3)
        conn.request('GET' if path=='/' else 'POST',path,json.dumps(value),
            {'Host':LOCAL,'Content-Type':'application/json','Origin':origin,'Authorization':'Bearer '+token})
        response=conn.getresponse()
        assert response.status==code,(path,response.status)
        data=response.read()
        conn.close()
        if path=='/frame' and code==200:
            assert response.getheader('Content-Type')=='image/jpeg'
            assert response.getheader('Cache-Control')=='no-store'
            return data
        return data if path=='/' else json.loads(data)
    assert b'Pair your laptop' in request('/')
    request('/control','up',401)
    request('/pair',s.pin,403,origin='https://example.org')
    request('/pair','bad',403)
    token=request('/pair',s.pin)
    request('/pair',s.pin,403)
    assert not request('/status',token=token)['desktop']
    request('/input','left',403,token)
    request('/frame','',403,token)
    from PIL import Image
    from live_view import encode
    from io import BytesIO
    frames=[]
    def synthetic():
        frames.append(True)
        return encode(Image.new('RGB',(1920,1080)),(96,96))
    s.capture=synthetic
    request('/frame','',401)
    request('/frame','',403,token,'https://example.org')
    assert not frames
    frame=request('/frame','',200,token)
    assert Image.open(BytesIO(frame)).size==(1280,720)
    s.tokens['Bearer '+token]=time.monotonic()
    request('/frame','',429,token)
    assert len(frames)==1
    events=[]
    s.input_sink=events.extend
    assert request('/status',token=token)['desktop']
    request('/input','left',401)
    for invalid in ('move:301,0','text:','text:a\n','scroll:2','unknown'):
        request('/input',invalid,400,token)
    assert not events
    for command in ('move:3,-6','left','right','scroll:-1','enter','backspace','text:A😀'):
        s.last_input=0
        request('/input',command,200,token)
    assert len(events)==16
    assert events[0].payload.mouse.y==-6
    assert [e.payload.mouse.flags for e in events[1:5]]==[2,4,8,16]
    assert events[5].payload.mouse.data==2**32-120
    assert events[6].payload.key.vk==13 and events[8].payload.key.vk==8
    assert [e.payload.key.scan for e in events[10::2]]==[65,0xd83d,0xde00]
    request('/plan','Open Chrome',401)
    request('/plan','Open Chrome then open an unknown tool',400,token)
    request('/plan','Open Spotify then paste',400,token)
    request('/control','search:Unknown:test',400,token)
    assert request('/plan','Open Chrome and Spotify',200,token)[1]['value']=='open:spotify'
    assert request('/plan','Open YouTube and search for music',200,token)[0]['value']=='search:YouTube:music'
    assert request('/plan','type Then please',200,token)[0]['value']=='text:Then please'
    assert request('/plan','Can you please bring up VS Code?',200,token)[0]['value']=='open:vs code'
    assert request('/plan','How is the battery?',200,token)==[]
    assert request('/plan','Turn down the volume',200,token)[0]['value']=='down'
    s.last_input=0
    request('/input','shortcut:copy',200,token)
    assert [e.payload.key.vk for e in events[-4:]]==[17,67,67,17]
    request('/control','other',400,token)
    for action in [*APPS,*KEYS]:
        s.last=0
        request('/control',action,200,token)
    assert calls==[*APPS,*KEYS]
    s.invite()
    second=request('/pair',s.pin)
    assert second!=token and request('/status',token=second)['count']==2
    request('/pair',s.pin,403)
    assert request('/status',token=token)['count']==2
    s.last_input=0
    request('/input','click:12345,456',200,second)
    assert events[-3].payload.mouse.flags==0x8001
    request('/input','click:65536,1',400,second)
    request('/control','stop',200,token)
    request('/status','',401,second)
    assert not s.running
    request('/status','',401,token)
    s.shutdown()
from unittest.mock import patch
from host import start_serve
with patch('host.subprocess.check_output',return_value=b'{}'), patch('host.subprocess.Popen') as launch:
    start_serve('tailscale.exe')
    launch.assert_called_once_with(['tailscale.exe','serve','http://'+LOCAL])
with patch('host.subprocess.check_output',return_value=b'{"Foreground":true}'), patch('host.subprocess.Popen') as launch:
    try: start_serve('tailscale.exe')
    except SystemExit: pass
    else: raise AssertionError
    launch.assert_not_called()
from features import Hub
from tempfile import TemporaryDirectory
with TemporaryDirectory() as temp:
    calls=[]
    hub=Hub(temp,APPS.keys()|KEYS.keys(),calls.append)
    hub.upload('test.txt',b'data')
    assert not hub.files()
    for bad in ('../test.txt','app.exe','CON.txt','C:notes.txt','bad.cmd'):
        try: hub.upload(bad,b'test')
        except ValueError: pass
        else: raise AssertionError(bad)
    (hub.shelf('To phone')/'test.txt').write_bytes(b'yes')
    assert hub.download('test.txt')==b'yes'
    with patch('features.time.strftime',side_effect=lambda fmt:'10:00' if fmt=='%H:%M' else '2026-12-13'):
        hub.update('save',json.dumps(dict(name='Focus',at='10:00',steps=['notes','calc'])))
        hub.tick()
        hub.tick()
        assert calls==['notes','calc']
        assert not Hub(temp,APPS,calls.append).armed
    try: hub.update('save',json.dumps(dict(name='No',at='',steps=['other'])))
    except ValueError: pass
    else: raise AssertionError
print('PASS')
