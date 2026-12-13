import commands, desktop_input, features, threading, base64
from http.server import ThreadingHTTPServer
import ctypes, json, os, secrets, socket, subprocess, time, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = 48736
LOCAL = f'127.0.0.1:{PORT}'
APPS = {'notes':'System32/notepad.exe','calc':'System32/calc.exe',
        'files':'explorer.exe','paint':'System32/mspaint.exe'}
KEYS = dict(previous=177, play=179, next=176, down=174, mute=173, up=175)
PAGE = Path(__file__).with_name('remote.html').read_bytes()

def perform(action):
    if action.startswith(('open:','personal:','search:')):
        return commands.launch(action)
    if action in APPS:
        app = Path(os.environ['SystemRoot']) / APPS[action]
        if action == 'paint' and not app.exists():
            app = Path(os.environ['LOCALAPPDATA']) / 'Microsoft/WindowsApps/mspaint.exe'
        subprocess.Popen([str(app)])
    elif action in KEYS:
        key = ctypes.windll.user32.keybd_event
        key(KEYS[action], 0, 0, 0)
        key(KEYS[action], 0, 2, 0)

class Remote(ThreadingHTTPServer):
    def __init__(self, domain=LOCAL, execute=perform, port=PORT, input_sink=None, capture=None,root=features.ROOT):
        super().__init__(('127.0.0.1', port), Handler)
        self.domain = domain
        self.origin = ('http://' if domain == LOCAL else 'https://') + domain
        self.execute = execute
        self.input_sink = input_sink
        self.last_input = 0
        self.capture = capture
        self.last_frame = 0
        self.pin = f'{secrets.randbelow(100000000):08}'
        self.deadline = time.monotonic()+300
        self.tries = 5
        self.tokens = {}
        self.extras=commands.catalog()
        self.hub=features.Hub(root,APPS.keys() | KEYS.keys() | self.extras.keys(),execute)
        self.frame_lock=threading.Lock()
        self.last_job=0
        self.running=True
        self.extra=False
        self.last = 0

    def invite(self):
        with self.hub.lock:
            if not self.tokens or len(self.tokens)>=4: return
            self.pin=f'{secrets.randbelow(100000000):08}'
            self.tries=5
            self.deadline=time.monotonic()+120
            self.extra=True
            print('Additional device code (2 min):',self.pin)

class Handler(BaseHTTPRequestHandler):
    timeout = 12
    def log_message(self, *args): pass

    def reply(self, code, data, mime=None):
        html = isinstance(data, bytes)
        body = data if html else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', mime or ('text/html' if html else 'application/json')+'; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; img-src blob:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') == self.server.domain and self.path == '/':
            return self.reply(200,PAGE)
        self.reply(404,'Unavailable')

    def do_POST(self):
        s = self.server
        now = time.monotonic()
        if (self.headers.get('Host') != s.domain or self.headers.get('Origin') != s.origin
            or self.headers.get('Content-Type') != ('application/octet-stream' if self.path=='/upload' else 'application/json')):
            return self.reply(403,'Wrong origin')
        if self.path=='/upload':
            key=self.headers.get('Authorization','')
            with s.hub.lock:
                if key not in s.tokens or now>=s.expiry: return self.reply(401,'Pair first')
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=features.LIMIT: raise ValueError
                name=base64.b64decode(self.headers.get('X-Name',''),validate=True).decode()
                data=self.rfile.read(size)
                if len(data)!=size: raise ValueError
                with s.hub.lock:
                    if key not in s.tokens or time.monotonic()>=s.expiry: return self.reply(401,'Session ended')
                    s.hub.upload(name,data)
            except FileExistsError: return self.reply(409,'Rename the file. A copy already exists.')
            except (OSError,ValueError): return self.reply(400,'Check name, type, size and available space.')
            return self.reply(200,'Received')
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0 < size <= 24000: raise ValueError
            value = json.loads(self.rfile.read(size))
            if not isinstance(value,str): raise ValueError
        except ValueError:
            return self.reply(400,'Invalid request')
        key=self.headers.get('Authorization','')
        with s.hub.lock:
            now=time.monotonic()
            if self.path=='/pair':
                if not s.running or (s.tokens and not s.extra) or now>=s.deadline or not s.tries:
                    return self.reply(403,'Pairing closed. Press P on Windows for an additional device.')
                s.tries-=1
                if value!=s.pin: return self.reply(403,f'Incorrect code. {s.tries} attempts left.')
                if not s.tokens: s.expiry=now+8*3600
                s.extra=False
                token=secrets.token_urlsafe(32)
                s.tokens['Bearer '+token]=0
                s.hub.note(f'Device paired · {len(s.tokens)} connected sessions')
                print('Paired. Press P here for another device or Ctrl+C to stop everyone.')
                return self.reply(200,token)
            if key not in s.tokens or now>=s.expiry:
                return self.reply(401,'Session ended. Pair again.')
            hub=s.hub
            if self.path=='/plan':
                try: return self.reply(200,commands.plan(value,hub.jobs,s.extras,s.input_sink is not None))
                except ValueError as error: return self.reply(400,str(error))
            if self.path=='/status':
                hub.tick()
                return self.reply(200,dict(name=socket.gethostname(),desktop=s.input_sink is not None,
                    view=s.capture is not None,stats=hub.samples,events=hub.events,count=len(s.tokens),
                    extras=s.extras,jobs=list(hub.jobs.values()),armed=list(hub.armed)))
            try:
                if self.path=='/files': return self.reply(200,hub.files())
                if self.path=='/download': return self.reply(200,hub.download(value),'application/octet-stream')
                if self.path in ('/save','/remove','/arm','/run'):
                    if self.path=='/run':
                        if now-s.last_job<1: return self.reply(429,'Wait a second')
                        s.last_job=now
                    hub.update(self.path[1:],value)
                    return self.reply(200,'Done')
            except (ValueError,KeyError,TypeError,OSError):
                return self.reply(400,'Check the name, steps, time or file.')
            if self.path=='/frame':
                if not s.capture: return self.reply(403,'Screen sharing disabled')
                if now-s.tokens[key]<.045: return self.reply(429,'Wait for next frame')
                s.tokens[key]=now
            if self.path=='/control' and value=='stop':
                s.tokens.clear()
                s.tries=0
                s.running=False
                return self.reply(200,'Stopped')
        if self.path=='/chat':
            try: return self.reply(200,features.chat(value))
            except Exception: return self.reply(503,'Local AI unavailable. Try a shorter question or check the engine folder.')
        if self.path=='/frame':
            try:
                with s.frame_lock:
                    if not s.running: return self.reply(401,'Stopped')
                    frame=s.capture()
            except (OSError,ValueError,RuntimeError): return self.reply(503,'Check Windows')
            return self.reply(200,frame,'image/jpeg')
        if self.path == '/input':
            if s.input_sink is None: return self.reply(403,'Desktop input disabled')
            try: events = desktop_input.records(value)
            except ValueError: return self.reply(400,'Unsupported input')
            if now-s.last_input < .009: return self.reply(429,'Slow down')
            s.last_input = now
            try: s.input_sink(events)
            except OSError: return self.reply(503,'Windows blocked input')
            return self.reply(200,'Sent')
        if self.path != '/control':
            return self.reply(404,'Unknown request')
        if value not in APPS and value not in KEYS and value not in s.extras and not commands.valid_search(value):
            return self.reply(400,'Unknown action')
        if now-s.last < .12: return self.reply(429,'Try again')
        s.last = now
        try: s.execute(value)
        except OSError: return self.reply(503,'Unavailable on this PC')
        return self.reply(200,'Sent')

def phone_config():
    import shutil
    exe = Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Tailscale' / 'tailscale.exe'
    if not exe.is_file():
        exe = shutil.which('tailscale.exe')
    if not exe:
        raise SystemExit('Install Tailscale for Windows, then restart Ultron.')
    try:
        status = json.loads(subprocess.check_output([str(exe),'status','--json'],timeout=10))
    except (OSError, subprocess.SubprocessError, ValueError):
        raise SystemExit('Could not read Tailscale status. Open Tailscale and reconnect.')
    domain = (status.get('Self') or {}).get('DNSName','').rstrip('.')
    if status.get('BackendState') != 'Running' or not domain.endswith('.ts.net'):
        raise SystemExit('Connect and sign in to Tailscale on Windows first.')
    return exe, domain

def start_serve(exe):
    config = json.loads(subprocess.check_output([exe,'serve','status','--json'],timeout=10))
    if config:
        raise SystemExit('Serve already configured. Stop the old Ultron Serve window with Ctrl+C first. Other configurations were left unchanged.')
    return subprocess.Popen([exe,'serve','http://'+LOCAL])

def main():
    (features.ROOT/'My shortcuts').mkdir(exist_ok=True)
    print('ULTRON 6   |   Up to four paired browsers   |   Up to 8 hours')
    print('All modes allow named apps, My shortcuts, web searches, system stats, routines, AI and transfers in From phone / To phone.')
    print('PHONE   Apps and media')
    print('INPUT   Apps, media, pointer and typing')
    print('LIVE    All of the above plus your entire primary screen, including notifications')
    print('LOCAL   Apps and media in a local browser')
    mode = input('Type a mode to consent, or press Enter to cancel: ').strip().upper()
    if mode not in ('PHONE','INPUT','LIVE','LOCAL'): return
    capture = None
    if mode == 'LIVE':
        try:
            from PIL import ImageGrab
            from live_view import capture
        except ImportError:
            raise SystemExit('Live view needs Pillow. Run python -m pip install Pillow')
        ctypes.windll.user32.SetProcessDPIAware()
    host = LOCAL
    if mode != 'LOCAL':
        exe,host = phone_config()
    sink = desktop_input.send if mode in ('INPUT','LIVE') else None
    with Remote(host,input_sink=sink,capture=capture) as server:
        proc = None
        try:
            if mode == 'LOCAL': webbrowser.open(server.origin)
            else: proc = start_serve(exe)
            if capture:
                print('SCREEN SHARING ENABLED. Close this window to revoke access.')
                ctypes.windll.kernel32.SetConsoleTitleW('Ultron - SCREEN SHARING ENABLED - Ctrl+C to stop')
            print('Open',server.origin,'\nPair within 5 minutes:',server.pin,'\nSTOP: press Ctrl+C here.')
            server.running = True
            server.timeout = .2
            import msvcrt
            server.hub.shelf('From phone')
            server.hub.shelf('To phone')
            while server.running and time.monotonic() < getattr(server,'expiry',server.deadline):
                if proc and proc.poll() is not None:
                    raise SystemExit('Serve ended. Check Tailscale and restart Ultron.')
                if msvcrt.kbhit() and msvcrt.getwch().lower()=='p': server.invite()
                if server.tokens: server.hub.tick()
                server.handle_request()
        finally:
            if proc and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
            print('Ultron stopped.')

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: pass
    except (OSError,subprocess.SubprocessError,ValueError) as exc:
        print('Could not start or maintain Ultron. Check Tailscale and close any older Ultron instance.',exc)
