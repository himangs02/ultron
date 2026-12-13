"""Local assistant, device telemetry, transfer shelf and bounded routines."""
import os, json, re, sys, threading, time, shutil
from pathlib import Path
import psutil

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT/'engine'
MODEL = ENGINE/'qwen.gguf'
LIMIT = 12*1024*1024
EXT = {'.jpg','.jpeg','.png','.heic','.webp','.txt','.pdf','.mp3','.mp4','.mov','.docx','.xlsx','.pptx'}
def safe_name(name):
    return (isinstance(name,str) and re.fullmatch(r'[\w][\w .()-]{0,115}',name)
            and not os.path.isreserved(name) and Path(name).suffix.lower() in EXT)

class Hub:
    def __init__(self,root,actions,execute):
        self.root=Path(root)
        self.actions=set(actions)
        self.execute=execute
        self.events=[]
        self.jobs={}
        self.armed={}
        self.lock=threading.RLock()
        self.samples={}
        self.next=0
        self.warn=set()
        self.read_jobs()

    def note(self,message):
        self.events.insert(0,time.strftime('%H:%M:%S')+'  '+message)
        del self.events[12:]

    def read_jobs(self):
        try:
            for job in json.loads((self.root/'routines.json').read_text(encoding='utf8')):
                self.validate(job)
                self.jobs[job['name']]=job
        except (OSError,ValueError,KeyError,TypeError):
            pass

    def validate(self,j):
        if not isinstance(j,dict) or set(j)!={'name','steps','at'}: raise ValueError
        if not re.fullmatch(r'[\w][\w -]{0,31}',j['name']): raise ValueError
        if not isinstance(j['steps'],list) or not 1<=len(j['steps'])<=6: raise ValueError
        if not all(x in self.actions for x in j['steps']): raise ValueError
        if not re.fullmatch(r'(?:(?:[01]\d|2[0-3]):[0-5]\d)?',j['at']): raise ValueError

    def update(self,op,value):
        if op=='save':
            j=json.loads(value)
            self.validate(j)
            name=j['name']
            if name not in self.jobs and len(self.jobs)>=20: raise ValueError
            self.jobs[name]=j
            self.armed.pop(name,None)
            if j['at']: self.armed[name]=''
        elif op=='remove':
            self.jobs.pop(value)
            self.armed.pop(value,None)
        elif op=='arm':
            if value in self.armed: self.armed.pop(value)
            elif self.jobs[value]['at']: self.armed[value]=''
            return
        elif op=='run':
            self.run(value)
            return
        else: raise ValueError
        tmp=self.root/'routines.tmp'
        tmp.write_text(json.dumps(list(self.jobs.values())),encoding='utf8')
        tmp.replace(self.root/'routines.json')

    def run(self,name):
        j=self.jobs[name]
        self.validate(j)
        for action in j['steps']: self.execute(action)
        self.note('Completed '+name)

    def tick(self):
        with self.lock:
            now=time.strftime('%H:%M')
            day=time.strftime('%Y-%m-%d')
            for name,last in list(self.armed.items()):
                if self.jobs[name]['at']==now and last!=day:
                    self.armed[name]=day
                    try: self.run(name)
                    except OSError: self.note('Could not complete '+name)
            if time.monotonic()<self.next: return
            self.next=time.monotonic()+3
            bat=psutil.sensors_battery()
            disk=psutil.disk_usage(str(self.root.anchor))
            self.samples=dict(cpu=round(psutil.cpu_percent()),ram=round(psutil.virtual_memory().percent),
                              battery=round(bat.percent) if bat else None,charging=bool(bat and bat.power_plugged),
                              free=round(disk.free/2**30,1),clock=now)
            for condition,msg in [(bat and not bat.power_plugged and bat.percent<=20,'Battery at 20% or lower'),
                                  (disk.free<5*2**30,'Less than 5 GB free'),(self.samples['ram']>=90,'Memory use at 90% or more')]:
                if condition and msg not in self.warn:
                    self.note(msg)
                    self.warn.add(msg)
                if not condition: self.warn.discard(msg)

    def shelf(self,folder):
        p=self.root/folder
        if p.is_symlink() or p.is_junction(): raise ValueError
        p.mkdir(exist_ok=True)
        return p

    def files(self):
        return [p.name for p in self.shelf('To phone').iterdir() if safe_name(p.name)
                and p.is_file() and not p.is_symlink() and p.stat().st_nlink==1 and p.stat().st_size<=LIMIT][:100]

    def download(self,name):
        if not safe_name(name) or name not in self.files(): raise ValueError
        with (self.shelf('To phone')/name).open('rb') as f: return f.read(LIMIT)

    def upload(self,name,data):
        if not safe_name(name) or not 0<len(data)<=LIMIT: raise ValueError
        folder=self.shelf('From phone')
        if shutil.disk_usage(folder).free<len(data)+512*2**20: raise ValueError
        if sum(p.stat().st_size for p in folder.iterdir() if p.is_file())+len(data)>256*2**20: raise ValueError
        with (folder/name).open('xb') as f: f.write(data)
        self.note('Received '+name)

model=None
thinking=threading.Lock()
def chat(value):
    global model
    turns=json.loads(value)
    if not isinstance(turns,list) or not 1<=len(turns)<=7 or len(turns)%2==0: raise ValueError
    if not all(isinstance(x,str) and 0<len(x)<=600 for x in turns): raise ValueError
    if not thinking.acquire(False): return 'The local model is busy. Try again shortly.'
    try:
        if model is None:
            sys.path[:0]=[str(ENGINE/'compat'),str(ENGINE)]
            from llama_cpp import Llama
            model=Llama(model_path=str(MODEL),n_ctx=2048,n_threads=4,verbose=False,chat_format='chatml')
        messages=[dict(role='system',content='You are Ultron, a concise, helpful chat assistant. You cannot access files, see the screen or perform actions. Never claim to perform tasks.')]
        for i,x in enumerate(turns):
            messages.append(dict(role='assistant' if i%2 else 'user',content=x[:320]))
        result=model.create_chat_completion(messages=messages,max_tokens=140,temperature=.45)
        return result['choices'][0]['message']['content'].strip()[:600]
    finally:
        thinking.release()
