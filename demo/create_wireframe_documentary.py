"""Create a 2:45 neon wireframe concept documentary for the mine monitor."""
from __future__ import annotations

import math
import shutil
import subprocess
import wave
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
WORK = OUT / "wireframe_render"
FINAL = OUT / "mine_safety_early_warning_concept_4k.mp4"
W, H, FPS = 1280, 720, 24
RENDER_FPS = 12
RATE = 44100
CYAN = (34, 219, 255)
ORANGE = (255, 143, 54)
RED = (255, 49, 66)
GREEN = (87, 255, 151)
GREY = (100, 113, 127)
WHITE = (223, 244, 251)
DIM = (87, 132, 148)
BLACK = (2, 5, 9)
_yy, _xx = np.mgrid[0:H, 0:W]
_glow = np.clip(1 - np.sqrt(((_xx - W * .63) / 870) ** 2 + ((_yy - H * .48) / 630) ** 2), 0, 1)
BACKGROUND = np.dstack([2 + _glow * 1.3, 5 + _glow * 4, 9 + _glow * 8]).astype(np.uint8)

# The supplied arc is retained while the 5-second end card is included in the
# requested 2:45 total. Narration expands the given lines without adding claims.
SCENES = [
    dict(title="THE PROBLEM", start=0, dur=20, voice="Rock falls in mines can happen in seconds. Most of the time, there is no warning. A changing rock face can be hard to watch by eye alone. This opening shows the problem, not a recorded mine event.", kind="rock"),
    dict(title="THE DEVICE IN THE MINE", start=20, dur=25, voice="Our concept device sits on rock. A piezo sensor picks up vibration from cracking. An accelerometer measures tilt and movement. An ESP thirty two chip collects and sends data. The accelerometer measures movement.", kind="device"),
    dict(title="THE DATA JOURNEY · MESH NETWORK", start=45, dur=25, voice="In the proposed mesh, each device passes data to its neighbors. A mesh is a network with more than one route. If one node fails, the signal can find another path. This is an architectural concept, not a verified feature of the current prototype.", kind="mesh"),
    dict(title="LOCAL SERVER AND AI", start=70, dur=25, voice="At the tunnel entrance, a local server checks signals. An AI model looks for patterns. A graph shows vibration. Machine noise appears dim. Local decisions do not need internet. This server setup is a concept, not a verified feature.", kind="server"),
    dict(title="THE ALERT · LOCAL FIRST", start=95, dur=25, voice="If the system finds a danger pattern, a local alarm could sound inside the mine. Workers see the exit path in green. This concept is not field tested. In a real emergency, follow site procedures.", kind="alarm"),
    dict(title="THE ANDROID APP · CLOUD", start=120, dur=25, voice="In this concept, event details sync through cloud to an Android app. The screen shows the zone, readings, event time, and status. The current app demo connects to a laptop over a local network. Cloud operation is not verified.", kind="app"),
    dict(title="FAILURE PATH AND SAFETY", start=145, dur=15, voice="One failed node, and the mesh reroutes. A local alarm is proposed for outages. This prototype is not proven to predict rockfall.", kind="resilience"),
    dict(title="MINE SAFETY EARLY WARNING SYSTEM", start=160, dur=5, voice="Mine safety. Early warning.", kind="end"),
]


def fnt(size: int, bold=False):
    p = Path(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf")
    if not p.exists():
        p = Path(r"C:\Windows\Fonts\arial.ttf")
    return ImageFont.truetype(str(p), size) if p.exists() else ImageFont.load_default()


def voice_wav(text: str, path: Path):
    safe = text.replace("'", "''")
    script = "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $v=$s.GetInstalledVoices() | Where-Object {$_.VoiceInfo.Gender -eq 'Male'} | Select-Object -First 1; if($v){$s.SelectVoice($v.VoiceInfo.Name)}; $s.Rate=-1; $s.Volume=92; $s.SetOutputToWaveFile('" + str(path).replace("'", "''") + "'); $s.Speak('" + safe + "'); $s.Dispose()"
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "Windows speech synthesis failed")


def rounded(canvas, box, radius=12, fill=(7, 17, 24), outline=CYAN, width=2):
    canvas.rounded_rectangle(box, radius, fill=fill, outline=outline, width=width)


class WireScene:
    def __init__(self, scene, t):
        self.scene, self.t, self.k = scene, t, scene["kind"]
        self.im = Image.fromarray(BACKGROUND.copy(), "RGB")
        self.d = ImageDraw.Draw(self.im)
        self.yaw = .16 * math.sin(t * .15) + (t / max(scene["dur"], 1) - .5) * .28
        self.cx = .1 * math.sin(t * .18)
        self.dolly = .55 * math.sin(math.pi * t / max(scene["dur"], 1))

    def project(self, x, y, z):
        a = self.yaw
        xr = x * math.cos(a) - z * math.sin(a) * .18
        zr = z + x * math.sin(a) * .42
        depth = max(2.4, zr + 5.0 - self.dolly + self.cx)
        focal = 600
        return (int(W * .5 + xr * focal / depth), int(H * .48 - y * focal / depth))

    def wire3(self, a, b, color=CYAN, width=1, pulse=False):
        pa, pb = self.project(*a), self.project(*b)
        self.d.line((pa, pb), fill=color, width=width)
        if pulse:
            q = (self.t * 1.75) % 1.0
            px, py = (int(pa[0] + (pb[0] - pa[0]) * q), int(pa[1] + (pb[1] - pa[1]) * q))
            r = 5 + int(2 * math.sin(self.t * 8))
            self.d.ellipse((px-r, py-r, px+r, py+r), fill=WHITE)
            self.d.ellipse((px-r*2, py-r*2, px+r*2, py+r*2), outline=color, width=1)

    def tunnel(self, pulse=False, rings=13):
        # Elliptical cross sections connected into a receding mine bore.
        zs = [1.0 + i * 1.48 for i in range(rings)]
        for z in zs:
            points = [self.project(2.5 * math.cos(a), 1.72 * math.sin(a), z) for a in np.linspace(0, 2*math.pi, 49)]
            self.d.line(points, fill=(27, 155, 180), width=1)
        for a in np.linspace(0, 2*math.pi, 20, endpoint=False):
            for i in range(len(zs)-1):
                self.wire3((2.5*math.cos(a), 1.72*math.sin(a), zs[i]), (2.5*math.cos(a), 1.72*math.sin(a), zs[i+1]), (24, 118, 143), 1, pulse and (i % 4 == int(self.t*2)%4))
        # Floor cross-lines and longitudinal rails.
        for z in np.arange(1.1, 19, 1.35):
            self.wire3((-2.5, -1.68, z), (2.5, -1.68, z), (24, 91, 112))
        for x in np.linspace(-2.4, 2.4, 11):
            self.wire3((x, -1.68, 1.1), (x, -1.68, 19), (23, 105, 125))

    def poly3(self, points, color, width=2, close=True):
        pairs = list(zip(points, points[1:])) + ([(points[-1], points[0])] if close else [])
        for a,b in pairs:
            self.wire3(a,b,color,width)

    def miners(self, color=CYAN, move=0):
        for mx, mz in [(-.85, 5.5), (.9, 7.0)]:
            drift = move * (1 if mx < 0 else .65)
            head = self.project(mx+drift, .52, mz)
            radius = 11
            self.d.ellipse((head[0]-radius,head[1]-radius,head[0]+radius,head[1]+radius),outline=color,width=2)
            pts = [self.project(mx+drift, y, mz) for y in [.38,.1,-.28,-.7]]
            self.d.line(pts, fill=color, width=2)
            for side in [-1,1]:
                sh=self.project(mx+drift+side*.2,.05,mz)
                hip=self.project(mx+drift,-.3,mz)
                hand=self.project(mx+drift+side*.4,-.3+0.06*math.sin(self.t*3+side),mz)
                self.d.line((sh,hand),fill=color,width=2)
                knee=self.project(mx+drift+side*.15,-.58,mz)
                foot=self.project(mx+drift+side*.22,-.82,mz)
                self.d.line((hip,knee,foot),fill=color,width=2)
            self.d.arc((head[0]-13,head[1]-13,head[0]+13,head[1]+8),180,345,fill=color,width=2)

    def chip(self, center, w, h, color, label):
        x,y=center
        rounded(self.d,(x-w//2,y-h//2,x+w//2,y+h//2),9,fill=(3,12,19),outline=color,width=2)
        self.d.text((x-w*.32,y-12),label,font=fnt(18,True),fill=color)
        for j in range(5):
            yy=y-h//3+j*h//6
            self.d.line((x-w//2-13,yy,x-w//2,yy),fill=color,width=2)
            self.d.line((x+w//2,yy,x+w//2+13,yy),fill=color,width=2)

    def mesh_nodes(self, count=9):
        nodes=[]
        for i in range(count):
            x=-2.0+(i%3)*2.0
            z=3+(i//3)*4.0
            y=-.3 + .23*math.sin(i*1.6)
            nodes.append((x,y,z))
        down=int(self.t*1.15)%count if self.k=='mesh' else -1
        for i,a in enumerate(nodes):
            for j in range(i+1,count):
                b=nodes[j]
                if abs(i%3-j%3)<=1 and abs(i//3-j//3)<=1:
                    c=(39,66,78) if i==down or j==down else (19,146,176)
                    self.wire3(a,b,c,1,i!=down and j!=down and ((i+j)%3==0))
        for i,(x,y,z) in enumerate(nodes):
            p=self.project(x,y,z)
            if i==down:
                c=GREY; r=9
            else:
                c=GREEN if self.k=='resilience' else CYAN; r=8
            self.d.ellipse((p[0]-r,p[1]-r,p[0]+r,p[1]+r),fill=(3,9,12),outline=c,width=3)
            self.d.ellipse((p[0]-3,p[1]-3,p[0]+3,p[1]+3),fill=c)
        return nodes,down

    def render(self):
        k,t=self.k,self.t
        # camera move is encoded by yaw and slight animated dolly shift.
        if k=='end':
            self.tunnel(rings=10)
            self.mesh_nodes(9)
            self.d.rectangle((0,0,W,H),fill=(0,0,0,0))
            self.d.rectangle((35,35,W-35,H-35),outline=(35,100,113),width=1)
            box=(130,235,1150,485)
            rounded(self.d,box,18,fill=(3,9,14),outline=CYAN,width=2)
            self.d.text((W//2,300),"MINE SAFETY",font=fnt(48,True),fill=WHITE,anchor="mm")
            self.d.text((W//2,375),"EARLY WARNING SYSTEM",font=fnt(35,True),fill=CYAN,anchor="mm")
            self.d.text((W//2,445),"CONCEPT VISUALIZATION",font=fnt(20,True),fill=ORANGE,anchor="mm")
            self.d.text((W//2,610),"LOGO SPACE",font=fnt(14,True),fill=(87,108,120),anchor="mm")
        else:
            if k != 'device':
                self.tunnel(pulse=k in ('mesh','server','alarm','app','resilience'),rings=12)
            if k=='rock':
                # Fracture lines around a faceted rock plate; block drops from roof.
                t0=t/max(self.scene['dur'],1)
                for side in (-1,1):
                    root=self.project(side*.42,1.3,4.1)
                    pts=[root]
                    for q in range(1,7):
                        pts.append(self.project(side*(.42+q*.12*math.sin(q*2)),1.3-q*.13,4.1+.1*math.cos(q*3)))
                    self.d.line(pts,fill=ORANGE,width=2)
                ydrop=max(0,t0-.38)*2.4
                rock=[(-.25,1.2-ydrop,4),(.45,1.25-ydrop,4),(.75,.8-ydrop,4.25),(.3,.45-ydrop,4.1),(-.25,.68-ydrop,3.9)]
                self.poly3(rock,ORANGE,2)
                self.miners(WHITE)
                self.d.text((78,380),"FRACTURE ACTIVITY",font=fnt(17,True),fill=ORANGE)
            elif k=='device':
                self.tunnel(rings=8)
                # Camera pushes in: node mounted at center foreground; sensor trio below.
                host=(W//2,350)
                self.chip(host,300,112,ORANGE,"SENSOR NODE")
                # Three exploded components, connected by copper traces.
                cols=[(245,"PIEZO SENSOR",ORANGE),(620,"ACCELEROMETER",CYAN),(995,"ESP32 CHIP",GREEN)]
                for x,label,c in cols:
                    rounded(self.d,(x-133,484,x+133,570),9,fill=(3,12,19),outline=c,width=2)
                    self.d.text((x,510),label,font=fnt(16,True),fill=c,anchor="mm")
                    self.d.text((x,542),"VIBRATION" if x==245 else ("TILT + MOTION" if x==620 else "COLLECT + SEND"),font=fnt(13),fill=WHITE,anchor="mm")
                    self.d.line((x,484,x,410),fill=c,width=2)
                for i in range(9):
                    x=360+i*68; y=414+int(5*math.sin(i+t*4))
                    self.d.ellipse((x-4,y-4,x+4,y+4),fill=WHITE)
                self.d.text((77,618),"CONCEPT DEVICE · PIEZO HARDWARE IS NOT CALIBRATED",font=fnt(14,True),fill=ORANGE)
            elif k=='mesh':
                self.tunnel(rings=10)
                self.mesh_nodes(9)
                self.d.text((77,378),"NODE OFFLINE · ROUTE RECALCULATED",font=fnt(16,True),fill=ORANGE)
            elif k=='server':
                self.mesh_nodes(6)
                rounded(self.d,(870,385,1128,605),12,fill=(4,13,20),outline=CYAN,width=2)
                self.d.text((898,401),"LOCAL SERVER",font=fnt(17,True),fill=CYAN)
                # Neural web inside a panel, animated signal graph beneath.
                layers=[[920,960],[1000,1025,1050],[1090,1120]]
                for li in range(len(layers)-1):
                    for x in layers[li]:
                        for nx in layers[li+1]: self.d.line((x,450+((x//17)%4)*28,nx,455+((nx//19)%4)*26),fill=(24,117,142),width=1)
                for layer in layers:
                    for j,x in enumerate(layer): self.d.ellipse((x-4,448+j*22,x+4,456+j*22),fill=CYAN)
                for q in range(150):
                    x=897+q*1.45; signal=math.sin(q*.15)*17+math.sin(q*.34)*6
                    c=ORANGE if 67<q<85 else CYAN
                    self.d.point((int(x),552+int(signal)),fill=c)
                self.d.line((900,580,1100,580),fill=(51,83,95),width=1)
                self.d.text((77,600),"DIM WAVES = REJECTED NOISE     ·     BRIGHT WAVE = EVENT TO REVIEW",font=fnt(14,True),fill=WHITE)
                # grey noise trace, then bright candidate pulse
                for q in range(120): self.d.point((90+q*2,510+int(12*math.sin(q*.27))),fill=(62,75,80))
            elif k=='alarm':
                self.mesh_nodes(8)
                self.miners(RED,move=min(.65,t*.055))
                # Green, explicit egress direction.
                pts=[self.project(-.8,-1.67,z) for z in np.arange(3,17,.15)]
                self.d.line(pts,fill=GREEN,width=4)
                for i in range(6):
                    z=5+i*1.35
                    p=self.project(-.8,-1.55,z)
                    self.d.polygon([(p[0]-10,p[1]-8),(p[0]+5,p[1]),(p[0]-10,p[1]+8)],fill=GREEN)
                p=self.project(1,1.45,6)
                pulse=0 if int(t*5)%2 else 1
                r=17+int((t*18)%25)
                self.d.ellipse((p[0]-r,p[1]-r,p[0]+r,p[1]+r),outline=RED,width=4)
                self.d.text((78,387),"LOCAL ALARM",font=fnt(20,True),fill=RED)
                self.d.text((78,417),"NO INTERNET REQUIRED · CONCEPT ONLY",font=fnt(14,True),fill=WHITE)
            elif k=='app':
                self.mesh_nodes(8)
                # dotted uplink and phone UI
                a=self.project(0,1.2,5)
                for q in range(9): self.d.ellipse((a[0]+q*18,a[1]-45-q*8,a[0]+q*18+4,a[1]-41-q*8),fill=CYAN)
                self.d.ellipse((a[0]+106,a[1]-150,a[0]+172,a[1]-102),outline=CYAN,width=2)
                rounded(self.d,(815,337,1070,644),26,fill=(3,10,17),outline=CYAN,width=3)
                rounded(self.d,(830,362,1055,615),12,fill=(8,19,27),outline=(37,93,106),width=1)
                self.d.text((848,378),"MINE MONITOR",font=fnt(15,True),fill=WHITE)
                self.d.text((847,412),"ZONE B-04",font=fnt(15,True),fill=ORANGE)
                self.d.text((847,439),"ALERT   /   REVIEW",font=fnt(13,True),fill=RED)
                for j,val in enumerate(["Vibration     0.82", "Tilt             0.11", "Event       14:32:08"]):
                    self.d.text((847,478+j*28),val,font=fnt(13),fill=CYAN)
                    self.d.line((846,501+j*28,1038,501+j*28),fill=(28,69,80),width=1)
                self.d.text((850,584),"SYNCED · CONCEPT",font=fnt(12,True),fill=GREEN)
                self.d.text((78,575),"CLOUD SYNC IS A PROPOSED EXTENSION",font=fnt(15,True),fill=ORANGE)
            elif k=='resilience':
                self.mesh_nodes(9)
                # Local server fallback and alternate route illuminate.
                rounded(self.d,(74,400,414,524),10,fill=(4,13,20),outline=GREEN,width=2)
                self.d.text((102,421),"LOCAL BACKUP",font=fnt(19,True),fill=GREEN)
                self.d.text((102,464),"INTERNET OFFLINE",font=fnt(14,True),fill=WHITE)
                self.d.text((666,580),"CONCEPT DESIGN · NOT FIELD VALIDATED",font=fnt(17,True),fill=ORANGE)
        # fixed cinematic typography and non-misleading provenance mark
        if k!='end':
            self.d.rectangle((0,0,W,94),fill=(0,0,0))
            self.d.text((76,24),self.scene['title'],font=fnt(21,True),fill=WHITE)
            self.d.text((W-80,30),"CONCEPT FILM   /   01",font=fnt(13,True),fill=CYAN,anchor="ra")
            self.d.rectangle((0,H-59,W,H),fill=(0,0,0))
            self.d.text((76,H-42),"CONCEPT VISUALIZATION  ·  SYNTHETIC DATA  ·  NOT FIELD VALIDATED",font=fnt(15,True),fill=ORANGE)
            # scene progress bar
            prog=max(0,min(1,t/self.scene['dur']))
            self.d.rectangle((0,H-3,int(W*prog),H),fill=CYAN)
        return self.im


def audio_track(work: Path):
    n_total=165*RATE
    mix=np.zeros(n_total,dtype=np.float32)
    rng=np.random.default_rng(481)
    # Low mine rumble: layered sub tones and very quiet filtered noise.
    tt=np.arange(n_total,dtype=np.float32)/RATE
    rumble=(np.sin(2*np.pi*43*tt)+.45*np.sin(2*np.pi*57*tt+.3)+.3*np.sin(2*np.pi*88*tt))*0.012
    noise=np.repeat(rng.normal(0,1,n_total//200+1).astype(np.float32),200)[:n_total]
    rumble+=noise*.028
    # slow cinematic tonal pulse
    pulse=(.5+.5*np.sin(2*np.pi*.19*tt))**5
    music=.006*pulse*np.sin(2*np.pi*54*tt)+.003*pulse*np.sin(2*np.pi*81*tt)
    mix += rumble + music
    # Sporadic mineral drips; rising glassy two-note pings for data transfers.
    for sec in [7.1,14.4,32.8,39.2,58.5,63.3,82.8,89.7,108.4,116.2,133.3,140.4,154.5]:
        start=int(sec*RATE); length=int(.48*RATE); q=np.arange(length)/RATE
        drip=(np.sin(2*np.pi*1180*q)*np.exp(-q*12)+.35*np.sin(2*np.pi*1730*q)*np.exp(-q*15))*.055
        mix[start:start+length]+=drip.astype(np.float32)
    for sec in [27,52,62,75,84,91,104,126,139,151,158]:
        start=int(sec*RATE); length=int(.32*RATE); q=np.arange(length)/RATE
        ping=(np.sin(2*np.pi*1046*q)+.45*np.sin(2*np.pi*1568*q))*np.exp(-q*13)*.028
        mix[start:start+length]+=ping.astype(np.float32)
    # Structural crack in the opening, layered short noise burst.
    start=int(11.5*RATE); length=int(.9*RATE); q=np.arange(length)/RATE
    crack=(rng.normal(0,1,length)*np.exp(-q*7)+.3*np.sin(2*np.pi*64*q)*np.exp(-q*4))*.2
    mix[start:start+length]+=crack.astype(np.float32)
    # brief, restrained synthetic alarm tone; remains below voice
    for sec in np.arange(97,119,.9):
        start=int(sec*RATE); length=int(.35*RATE); q=np.arange(length)/RATE
        siren=(np.sin(2*np.pi*(630+180*np.sin(q*6))*q))*np.exp(-q*4)*.027
        mix[start:start+length]+=siren.astype(np.float32)
    # Generate and lay narration with brief head room; retain exact scene timing.
    for i,s in enumerate(SCENES):
        wav=work/f"voice_{i+1}.wav"
        voice_wav(s['voice'],wav)
        with wave.open(str(wav),'rb') as src:
            sr=src.getframerate(); ch=src.getnchannels(); width=src.getsampwidth(); data=src.readframes(src.getnframes())
        if width==2: speech=np.frombuffer(data,dtype='<i2').astype(np.float32)/32768
        elif width==4: speech=np.frombuffer(data,dtype='<i4').astype(np.float32)/2147483648
        else: raise RuntimeError(f"Unsupported speech sample width: {width}")
        if ch>1: speech=speech.reshape(-1,ch).mean(axis=1)
        if sr!=RATE: speech=cv2.resize(speech.reshape(1,-1),(int(len(speech)*RATE/sr),1),interpolation=cv2.INTER_LINEAR).ravel()
        offset=int((s['start']+.8)*RATE)
        available=max(0,min(len(speech),n_total-offset))
        if available:
            speech=speech[:available]
            # duck score under speech, with smooth fades at utterance edges
            fade=min(int(.18*RATE),len(speech)//3)
            env=np.ones(len(speech),np.float32)
            if fade:
                env[:fade]=np.linspace(0,1,fade); env[-fade:]=np.linspace(1,0,fade)
            mix[offset:offset+available] += speech*env*.82
            mix[max(0,offset-int(.15*RATE)):offset+available] *= .72
    # soft limiter, stereo 24-bit-ready 16-bit WAV
    mix=np.tanh(mix*1.35)*.78
    pcm=np.clip(mix*32767,-32768,32767).astype('<i2')
    stereo=np.column_stack([pcm,pcm]).ravel()
    wavout=work/'soundtrack.wav'
    with wave.open(str(wavout),'wb') as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes(stereo.tobytes())
    return wavout


def main():
    if WORK.exists():
        if WORK.resolve().parent != OUT.resolve():
            raise RuntimeError("Unexpected render working path")
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    soundtrack=audio_track(WORK)
    # Stream vector animation to FFmpeg; encode at cinematic 24 fps and upscale
    # its clean antialiased 720p wireframe render to a true UHD 3840x2160 frame.
    cmd=[ffmpeg,'-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(RENDER_FPS),'-i','-','-i',str(soundtrack),'-vf',f'fps={FPS},scale=3840:2160:flags=lanczos,format=yuv420p','-t','165','-c:v','libx264','-preset','medium','-crf','20','-profile:v','high','-level:v','5.1','-c:a','aac','-b:a','192k','-ar',str(RATE),'-movflags','+faststart',str(FINAL)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        for scene in SCENES:
            frames=scene['dur']*RENDER_FPS
            for fi in range(frames):
                t=fi/RENDER_FPS
                frame=WireScene(scene,t).render().convert('RGB')
                proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err=proc.stderr.read().decode('utf-8','replace')
        code=proc.wait()
        if code: raise RuntimeError(err[-4000:])
    except Exception:
        if proc.poll() is None: proc.kill()
        raise
    # Verify container properties using the app's video inspection tool in the calling workflow.
    print(f"Created {FINAL} ({FINAL.stat().st_size:,} bytes); 165 s; 3840x2160; 24 fps")
    # retain the exact voiceover for review and future edits
    transcript=['MINE SAFETY EARLY WARNING SYSTEM — CONCEPT DOCUMENTARY','Duration: 02:45 | 3840×2160 | 24 fps','Persistent note: CONCEPT VISUALIZATION · SYNTHETIC DATA · NOT FIELD VALIDATED','']
    for s in SCENES:
        transcript.extend([f"{s['start']//60:02d}:{s['start']%60:02d} — {s['title']}",s['voice'],''])
    (ROOT/'demo'/'WIREFRAME_DOCUMENTARY_TRANSCRIPT.txt').write_text('\n'.join(transcript),encoding='utf-8')
    shutil.rmtree(WORK)


if __name__=='__main__':
    main()
