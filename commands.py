"""Turn user text into a preview of bounded Windows actions. No shell text."""
import difflib, os, re, subprocess
from pathlib import Path
from urllib.parse import quote_plus

ROOT=Path(__file__).resolve().parent
PROGRAMS={
 'Google Chrome':'Chrome','Microsoft Edge':'MSEdge','Spotify':'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify',
 'Discord':'com.squirrel.Discord.Discord','Telegram':'Telegram.TelegramDesktop',
 'Word':'Microsoft.Office.WINWORD.EXE.15','Excel':'Microsoft.Office.EXCEL.EXE.15',
 'PowerPoint':'Microsoft.Office.POWERPNT.EXE.15','OneNote':'Microsoft.Office.ONENOTE.EXE.15',
 'VS Code':'Microsoft.VisualStudioCode','Antigravity':'Google.AntigravityIDE','Steam':'Valve.Steam.Client',
 'Clock':'Microsoft.WindowsAlarms_8wekyb3d8bbwe!App','Photos':'Microsoft.OneDrive.Photos_8wekyb3d8bbwe!OneDrive.App',
 'Zoom':'zoom.us.Zoom Video Meetings','ChatGPT':'OpenAI.Codex_2p2nqsd0c76g0!App',
 'Snipping Tool':'Microsoft.ScreenSketch_8wekyb3d8bbwe!App'
}
SITES={'YouTube':'www.youtube.com','Gmail':'mail.google.com','Google':'www.google.com',
 'Google Drive':'drive.google.com','WhatsApp Web':'web.whatsapp.com','GitHub':'github.com',
 'Google Maps':'maps.google.com','Netflix':'www.netflix.com','Google Calendar':'calendar.google.com',
 'Instagram':'www.instagram.com','LinkedIn':'www.linkedin.com','Reddit':'www.reddit.com'}
SETTINGS={'Settings':'','WiFi':'network-wifi','Bluetooth':'bluetooth','Sound settings':'sound',
 'Display settings':'display','Battery settings':'batterysaver','Windows Update':'windowsupdate'}
FOLDERS={name:Path.home()/name for name in ('Downloads','Documents','Desktop','Pictures','Videos','Music')}
FOLDERS.update({'Ultron folder':ROOT,'From phone':ROOT/'From phone','To phone':ROOT/'To phone'})
SEARCH={'Google':'https://www.google.com/search?q=','YouTube':'https://www.youtube.com/results?search_query=',
 'Maps':'https://www.google.com/maps/search/?api=1&query=','Spotify':'https://open.spotify.com/search/'}
BASE={'files':'Explorer','notes':'Notepad','calc':'Calculator','paint':'Paint','up':'Volume up',
 'down':'Volume down','next':'Next track','previous':'Previous track','play':'Play or pause','mute':'Toggle mute'}
def norm(text):
    return re.sub(r'[^a-z0-9]+',' ',text.lower()).strip()
def catalog():
    out={}
    for name in [*PROGRAMS,*SITES,*SETTINGS,*FOLDERS]:
        out['open:'+norm(name)]=name
    folder=ROOT/'My shortcuts'
    if folder.is_dir():
        for link in folder.glob('*.lnk'):
            if re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9 _-]{0,38}',link.stem):
                out['personal:'+link.stem]=link.stem+' shortcut'
    return out

def launch(key):
    if key.startswith('search:'):
        _,site,query=key.split(':',2)
        os.startfile(SEARCH[site]+quote_plus(query))
        return
    name=catalog().get(key)
    if not name: raise OSError('Unavailable')
    if key.startswith('personal:'):
        os.startfile(str(ROOT/'My shortcuts'/(key[9:]+'.lnk')))
    elif name in PROGRAMS:
        subprocess.Popen([str(Path(os.environ['SystemRoot'])/'explorer.exe'),r'shell:AppsFolder'+'\\'+PROGRAMS[name]])
    elif name in FOLDERS:
        if not FOLDERS[name].is_dir(): raise OSError('Missing folder')
        os.startfile(str(FOLDERS[name]))
    elif name in SETTINGS: os.startfile('ms-settings:'+SETTINGS[name])
    elif name in SITES: os.startfile('https://'+SITES[name]+'/')

def valid_search(value):
    bits=value.split(':',2)
    return len(bits)==3 and bits[0]=='search' and bits[1] in SEARCH and 0<len(bits[2])<=240 and bits[2].isprintable()

SHORT={'copy':'C','paste':'V','cut':'X','undo':'Z','redo':'Y','select all':'A','save':'S',
 'new tab':'T','next tab':9,'find':'F','refresh':116,'switch window':9,'zoom in':187,'zoom out':189,
 'reset zoom':'0','full screen':122,'escape':27,'tab':9,'space':32}
ALT={'file explorer':'explorer','windows explorer':'explorer','my computer':'explorer','notes':'notepad',
 'note pad':'notepad','calc':'calculator','chrome':'google chrome','browser':'google chrome','edge':'microsoft edge',
 'visual studio code':'vs code','vscode':'vs code','anti gravity':'antigravity','chat gpt':'chatgpt','codex':'chatgpt',
 'ms word':'word','microsoft word':'word','ms excel':'excel','power point':'powerpoint','you tube':'youtube',
 'whatsapp':'whatsapp web','whats app':'whatsapp web','wi fi':'wifi','wifi settings':'wifi','bluetooth settings':'bluetooth',
 'maps':'google maps','photos folder':'pictures','download':'downloads','calendar':'google calendar',
 'music player':'spotify','mail':'gmail','windows settings':'settings','fullscreen':'full screen',
 'switch apps':'switch window','switch windows':'switch window','save file':'save','reload':'refresh',
 'open new tab':'new tab','open a new tab':'new tab','go fullscreen':'full screen','select everything':'select all'}
MEDIA={
 'up':r'(?:louder|make (?:it|the music) louder|turn it up|(?:turn |raise |increase |boost )?(?:the )?(?:volume|sound)(?: up)?|turn up (?:the )?(?:volume|sound))',
 'down':r'(?:quieter|make (?:it|the music) quieter|turn it down|(?:turn )?(?:the )?(?:volume|sound) down|(?:lower|reduce|decrease|turn down) (?:the )?(?:volume|sound))',
 'play':r'(?:play|pause|resume|play pause|stop music)(?: (?:the |my )?(?:music|song|video|track|playback))?',
 'next':r'(?:skip|next|skip to next)(?: (?:this |the )?(?:song|track|video))?',
 'previous':r'(?:previous|last|go back one)(?: (?:song|track|video))?',
 'mute':r'(?:mute|unmute|toggle mute)(?: (?:the |my )?(?:volume|sound|pc|laptop|audio))?'}
def one(raw,jobs,extras,desktop):
    raw=re.sub(r'^(?:(?:hey )?ultron[ ,]+|(?:please|can you|could you|would you|will you|i want you to|i need you to|kindly|just) +)+','',raw.strip(),flags=re.I)
    if not re.match(r'^(?:type|write) ',raw,re.I): raw=re.sub(r'\s+(?:please|for me|on my (?:pc|computer|laptop))[\s.!?]*$','',raw,flags=re.I)
    q=norm(raw)
    def item(path,value,title):
        if path=='input' and not desktop: raise ValueError('Restart in INPUT or LIVE mode for keyboard commands.')
        return dict(path=path,value=value,title=title)
    for name,j in jobs.items():
        if q in (norm(name),'run '+norm(name),'start '+norm(name),'activate '+norm(name)):
            return item('run',name,'Run '+name+' · '+', '.join({**BASE,**extras}.get(x,x) for x in j['steps']))
    typed=re.fullmatch(r'(?:type|write|type out) (.+)',raw,re.I)
    if typed:
        text=typed[1]
        if len(text)>120 or not text.isprintable(): raise ValueError('Type one line of up to 120 characters.')
        return item('input','text:'+text,'Type in the active window: '+text)
    if q in ('play some music','play some songs','start playing music','start the music','pause playback','pause it','resume it'):
        return item('control','play',BASE['play'])
    search=re.fullmatch(r'(?:(?:search|look up|find)(?: on)?(?: (google|youtube|maps|spotify))?(?: for)?|google|play) (.+?)(?: on (google|youtube|maps|spotify))?',raw,re.I)
    if search and q not in ('play music','play the music','play my music','play video','play song','play the song','play the video','play pause') and not re.fullmatch(MEDIA['play'],q):
        provider=(search[1] or search[3] or ('youtube' if q.startswith('play ') else 'google')).lower()
        site=next(k for k in SEARCH if k.lower()==provider)
        term=search[2].strip()
        key='search:'+site+':'+term
        if not valid_search(key): raise ValueError('Keep the search under 241 characters.')
        return item('control',key,'Search '+site+' for “'+term+'”')
    if q not in ('volume','sound','the sound','the volume','turn volume','turn sound'):
        for k,rx in MEDIA.items():
            if re.fullmatch(rx,q): return item('control',k,BASE[k])
    key=ALT.get(q,q).removeprefix('press ')
    if key in SHORT or key in ('enter','backspace','left click','right click','scroll up','scroll down'):
        code={'left click':'left','right click':'right','scroll up':'scroll:1','scroll down':'scroll:-1',
              'enter':'enter','backspace':'backspace'}.get(key,'shortcut:'+key)
        return item('input',code,key.capitalize()+' in active window')
    target=re.sub(r'^(?:open up|open|launch|start|run|bring up|pull up|show me|take me to|go to|load|switch to|fire up) (?:my |the )?','',q)
    names={norm(name):k for k,name in {**BASE,**extras}.items()}
    for k in extras:
        if k.startswith('personal:'): names.setdefault(norm(k[9:]),k)
    target=ALT.get(target,target)
    if target not in names: target=re.sub(r' (?:app|folder|application|website|com)$','',target)
    target=ALT.get(target,target)
    if target in names:
        k=names[target]
        return item('control',k,('Open ' if k not in MEDIA else '')+{**BASE,**extras}[k])
    if target!=q or re.match(r'^(?:delete|install|send|close|kill|shutdown|shut down|restart|turn|change|set|move|download|create|lock|power|uninstall|enable|disable|stop|connect|disconnect|execute) ',q+' '):
        near=difflib.get_close_matches(target,names,n=1,cutoff=.72)
        raise ValueError('Did you mean “Open '+near[0]+'”?' if near else 'I cannot do that yet. Check Commands, or add a named Windows shortcut to My shortcuts and restart Ultron.')
    return None

def plan(text,jobs,extras,desktop):
    if not text or len(text)>480: raise ValueError('Use up to 480 characters.')
    if re.match(r'^(?:type|write) ',text,re.I): return [one(text,jobs,extras,desktop)]
    pieces=re.split(r'\s*(?:;|,\s*then\b|\band then\b|\bthen\b|\band\b(?=\s+(?:open|launch|run|start|play|pause|mute|search|turn|increase|lower|next|bring up)\b))\s*',text,flags=re.I)
    if len(pieces)>6: raise ValueError('Use at most six commands.')
    result=[]
    for piece in pieces:
        if result and result[-1]['value'] in ('open:youtube','open:spotify','open:google maps','open:google'):
            site={'open:google maps':'Maps','open:youtube':'YouTube','open:spotify':'Spotify','open:google':'Google'}[result[-1]['value']]
            follow=re.fullmatch(r'(?:search(?: for)?|look up|find) (.+)',piece,re.I)
            if follow and not re.search(r'(^| on )(?:google|youtube|spotify|maps)\b',follow[1],re.I):
                piece='search '+site+' for '+follow[1]
                result.pop()
        if re.match(r'^(?:open|start|launch) ',piece,re.I) and ' and ' in piece.lower() and not re.match(r'^(?:open|start|launch) (?:my )?[^ ]+ shortcut$',piece,re.I):
            parts=re.split(r' and ',piece,flags=re.I)
            sub=[one(x if i==0 else 'open '+x,jobs,extras,desktop) for i,x in enumerate(parts)]
            if len(sub)+len(result)>6 or any(not x or x['path']!='control' for x in sub): raise ValueError('Use up to six named apps.')
            result.extend(sub)
            continue
        step=one(piece,jobs,extras,desktop)
        if not step:
            if len(pieces)==1: return []
            raise ValueError('I did not understand “'+piece+'”. Nothing was sent.')
        result.append(step)
    if len(result)>1 and any(x['path']=='input' for x in result):
        raise ValueError('Send keyboard and click requests separately so you can check the active window.')
    return result
