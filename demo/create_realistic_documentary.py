"""Assemble generated photorealistic mine CGI keyframes into a 2:45 film."""
from __future__ import annotations

import importlib.util
import math
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs'
KEYS=OUT/'mine_cgi_keyframes'
WORK=OUT/'realistic_render'
FINAL=OUT/'mine_safety_early_warning_realistic_4k.mp4'
W,H,IN_FPS,OUT_FPS=1280,720,12,24
CYAN=(22,216,245); ORANGE=(255,157,62); RED=(255,61,67); GREEN=(92,247,139); WHITE=(241,247,248)

spec=importlib.util.spec_from_file_location('wire_template',ROOT/'demo'/'create_wireframe_documentary.py')
base=importlib.util.module_from_spec(spec); sys.modules[spec.name]=base; spec.loader.exec_module(base)

SCENES=[
 dict(title='THE PROBLEM',start=0,dur=20,voice='Rock falls in mines can happen in seconds. Most of the time, there is no warning. This is a concept visualization using synthetic data, not a field warning system.',image='scene_01_problem.png',focus=(.50,.48),zoom=1.02,kind='problem'),
 dict(title='THE DEVICE IN THE MINE',start=20,dur=25,voice='Our concept device sits inside the mine. A piezo sensor detects vibration. An accelerometer measures tilt and movement. An ESP thirty two chip collects and sends data.',image='scene_02_device.png',focus=(.60,.46),zoom=1.035,kind='device'),
 dict(title='THE DATA JOURNEY · MESH NETWORK',start=45,dur=25,voice='Each proposed device passes data to its neighbors. If one node fails, a mesh network can find another path. Mesh means multiple routes. This network is a design concept, not a tested project feature.',image='scene_03_mesh.png',focus=(.50,.49),zoom=1.04,kind='mesh'),
 dict(title='THE LOCAL SERVER AND AI',start=70,dur=25,voice='A local server could run an AI model. It checks vibration patterns, looking for a crack signal while setting aside machine noise. This server path is a concept, not field validated.',image='scene_04_server.png',focus=(.65,.48),zoom=1.035,kind='server'),
 dict(title='THE ALERT · LOCAL FIRST',start=95,dur=25,voice='A danger decision in this concept activates a local alarm first. Workers follow a green exit path. Internet is not needed for a local alarm in this design. This path has not been field tested.',image='scene_05_alarm.png',focus=(.52,.48),zoom=1.03,kind='alarm'),
 dict(title='THE ANDROID APP · CLOUD',start=120,dur=25,voice='The proposed cloud path sends event time, zone and sensor readings to a supervisor Android app. Today the project app connects to a laptop over a local network. Cloud sync is not implemented.',image='scene_06_app.png',focus=(.58,.48),zoom=1.025,kind='app'),
 dict(title='FAILURE PATH AND SAFETY',start=145,dur=15,voice='A node fails. The mesh reroutes. A backup local alarm is proposed. This prototype is not proven to predict rockfall.',image='scene_07_safe_network.png',focus=(.50,.48),zoom=1.015,kind='failure'),
 dict(title='MINE SAFETY EARLY WARNING SYSTEM',start=160,dur=5,voice='Mine safety. Early warning.',image='scene_07_safe_network.png',focus=(.50,.48),zoom=1.0,kind='end'),
]

def fitfont(size,bold=False):
    p=Path(r'C:\Windows\Fonts\segoeuib.ttf' if bold else r'C:\Windows\Fonts\segoeui.ttf')
    if not p.exists(): p=Path(r'C:\Windows\Fonts\arial.ttf')
    return ImageFont.truetype(str(p),size) if p.exists() else ImageFont.load_default()

def rounded(draw,box,r=10,fill=(5,11,16,210),outline=(22,216,245,180),width=1):
    draw.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=width)

def crop_camera(src,scene,phase):
    # A slow dolly plus a restrained lateral crane/orbit across the still CGI plate.
    zoom=1+(.035*phase*scene['zoom'])
    iw,ih=src.size
    target=(int(W*zoom),int(H*zoom))
    frame=src.resize(target,Image.Resampling.LANCZOS)
    cx=int((frame.width-W)*scene['focus'][0] + (frame.width-W)*.08*math.sin(phase*math.pi))
    cy=int((frame.height-H)*scene['focus'][1] + (frame.height-H)*.12*math.sin(phase*math.pi))
    cx=max(0,min(cx,frame.width-W)); cy=max(0,min(cy,frame.height-H))
    return frame.crop((cx,cy,cx+W,cy+H)).convert('RGB')

def draw_title(im,scene,t):
    d=ImageDraw.Draw(im,'RGBA')
    # Cinematic, readable component callouts and restrained section labels.
    if scene['kind']=='end':
        veil=Image.new('RGBA',(W,H),(0,0,0,0)); vd=ImageDraw.Draw(veil,'RGBA')
        vd.rectangle((0,0,W,H),fill=(0,0,0,112))
        im=Image.alpha_composite(im.convert('RGBA'),veil)
        d=ImageDraw.Draw(im,'RGBA')
        alpha=int(255*max(0,min(1,(t-.05)/.4))*max(0,min(1,(scene['dur']-t)/1.25)))
        d.rounded_rectangle((130,212,1150,476),radius=20,fill=(2,8,12,int(alpha*.68)),outline=(22,216,245,int(alpha*.72)),width=2)
        d.text((640,288),'MINE SAFETY',font=fitfont(45,True),fill=(241,247,248,alpha),anchor='mm')
        d.text((640,350),'EARLY WARNING SYSTEM',font=fitfont(33,True),fill=(22,216,245,alpha),anchor='mm')
        d.text((640,418),'CONCEPT VISUALIZATION',font=fitfont(18,True),fill=(255,157,62,alpha),anchor='mm')
        d.text((640,540),'',font=fitfont(14),fill=(241,247,248,alpha),anchor='mm') # open logo space
        return im.convert('RGB')
    # Header vignette and small cinematic slug.
    d.rectangle((0,0,W,67),fill=(0,0,0,156))
    d.text((48,22),scene['title'],font=fitfont(19,True),fill=(241,247,248,245))
    d.text((W-48,25),'MINE SYSTEMS  /  CONCEPT',font=fitfont(12,True),fill=(22,216,245,230),anchor='ra')
    d.rectangle((0,H-47,W,H),fill=(0,0,0,175))
    d.text((48,H-32),'CONCEPT VISUALIZATION   ·   SYNTHETIC DATA   ·   NOT FIELD VALIDATED',font=fitfont(13,True),fill=(255,176,93,245))
    d.rectangle((0,H-2,int(W*max(0,min(1,t/scene['dur']))),H),fill=CYAN)
    if scene['kind']=='device' and 1.5<t<22:
        labels=[('PIEZO SENSOR','rock vibration',ORANGE),('ACCELEROMETER','tilt + movement',CYAN),('ESP32','collect + send',GREEN)]
        x0=72; width=355; gap=12
        for i,(name,desc,c) in enumerate(labels):
            x=x0+i*(width+gap); y=H-145
            rounded(d,(x,y,x+width,y+70),8,fill=(4,9,12,207),outline=(*c,210),width=2)
            d.text((x+16,y+11),name,font=fitfont(14,True),fill=(*c,255))
            d.text((x+16,y+39),desc,font=fitfont(13),fill=(241,247,248,245))
    elif scene['kind']=='mesh' and t>1:
        rounded(d,(54,100,365,152),8,fill=(2,7,10,170),outline=(22,216,245,120))
        msg='NODE OFFLINE  →  ROUTE FOUND' if t<17 else 'MESH NETWORK · CONCEPT'
        d.text((72,115),msg,font=fitfont(13,True),fill=(255,176,93,255) if t<17 else (*CYAN,255))
    elif scene['kind']=='server':
        rounded(d,(54,98,400,151),8,fill=(2,7,10,162),outline=(22,216,245,125))
        d.text((72,114),'LOCAL SERVER  ·  AI SIGNAL REVIEW',font=fitfont(13,True),fill=(22,216,245,255))
        rounded(d,(54,160,400,202),7,fill=(2,7,10,146),outline=(255,157,62,110))
        d.text((72,174),'BRIGHT: EVENT   ·   DIM: NOISE',font=fitfont(12,True),fill=(241,247,248,245))
    elif scene['kind']=='alarm':
        if int(t*2)%2==0:
            d.ellipse((W-95,93,W-62,126),outline=(255,61,67,240),width=4)
            d.ellipse((W-105,83,W-52,136),outline=(255,61,67,120),width=2)
        rounded(d,(54,103,352,152),8,fill=(4,5,7,175),outline=(255,61,67,170))
        d.text((73,117),'LOCAL ALARM · CONCEPT',font=fitfont(13,True),fill=(255,86,91,255))
    elif scene['kind']=='app':
        rounded(d,(53,104,383,230),8,fill=(2,7,10,191),outline=(22,216,245,140))
        d.text((71,117),'SUPERVISOR DASHBOARD',font=fitfont(13,True),fill=(22,216,245,255))
        for i,line in enumerate(['ZONE  B-04    /    ALERT','VIBRATION  0.82','EVENT  14:32:08']):
            d.text((71,145+i*22),line,font=fitfont(12,True),fill=(255,157,62,255) if i==0 else (241,247,248,245))
        d.text((71,219),'CLOUD PATH · PROPOSED',font=fitfont(10,True),fill=(255,176,93,250))
    elif scene['kind']=='failure':
        # Early failure cue and an animated recovery pulse, then all-green network.
        if t<6:
            x=int(W*(.38+.15*min(1,t/5))); y=int(H*.42)
            d.ellipse((x-11,y-11,x+11,y+11),fill=(87,93,94,245),outline=(220,225,225,230),width=2)
            d.line((x-2,y+20,x+120,y+75),fill=(22,216,245,220),width=4)
            q=(t*1.2)%1
            px=int(x+q*120); py=int(y+20+q*55)
            d.ellipse((px-5,py-5,px+5,py+5),fill=(226,253,255,255),outline=(22,216,245,255),width=2)
            rounded(d,(54,101,367,151),8,fill=(2,7,10,176),outline=(255,157,62,160))
            d.text((71,115),'NODE LOST · REROUTING',font=fitfont(13,True),fill=(255,176,93,255))
        else:
            rounded(d,(54,101,382,151),8,fill=(2,7,10,168),outline=(92,247,139,170))
            d.text((71,115),'ROUTE RESTORED · SAFE STATE',font=fitfont(13,True),fill=(92,247,139,255))
            for x,y in [(450,235),(640,296),(858,220),(1015,345),(719,440)]:
                d.ellipse((x-6,y-6,x+6,y+6),fill=(92,247,139,255))
    return im.convert('RGB')

def make_frame(scene,source,t,seed):
    phase=t/scene['dur']
    im=crop_camera(source,scene,phase)
    # Fine moving dust catches the headlamp beams and gives the photographic plates life.
    arr=np.array(im)
    h,w=arr.shape[:2]
    rng=np.random.default_rng(seed)
    count=22 if scene['kind']!='end' else 8
    for i in range(count):
        x=int((rng.random()*w + t*(4+i%7))%w)
        y=int((rng.random()*h - t*(3+i%5))%h)
        radius=1 if i%4 else 2
        color=(116,153,166) if i%3 else (192,157,112)
        cv2.circle(arr,(x,y),radius,color,-1,lineType=cv2.LINE_AA)
    # Sparse travelling light pulses follow visible wiring/routes in the relevant shots.
    if scene['kind'] in ('mesh','server','app'):
        px=int(w*(.24+.45*((t*.63)%1))); py=int(h*(.60+.025*math.sin(t*1.4)))
        cv2.circle(arr,(px,py),11,(90,205,220),2,lineType=cv2.LINE_AA)
        cv2.circle(arr,(px,py),4,(212,255,255),-1,lineType=cv2.LINE_AA)
    if scene['kind']=='alarm':
        if int(t*2)%2==0:
            cv2.circle(arr,(int(w*.91),int(h*.21)),13,(50,45,245),3,lineType=cv2.LINE_AA)
    im=Image.fromarray(arr,'RGB')
    im=draw_title(im,scene,t)
    if scene['kind']=='end':
        # Actual fade to black, preserving the logo-safe footer area.
        f=max(0,min(1,(scene['dur']-t)/1.2))
        if f<1:
            im=Image.blend(Image.new('RGB',(W,H),(0,0,0)),im,f)
    return im

def main():
    if not KEYS.is_dir(): raise FileNotFoundError(KEYS)
    if WORK.exists():
        if WORK.resolve().parent!=OUT.resolve(): raise RuntimeError('Unexpected render working path')
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    images={}
    for s in SCENES:
        path=KEYS/s['image']
        if not path.exists(): raise FileNotFoundError(path)
        images[s['kind']]=Image.open(path).convert('RGB')
    # Reuse the already-composed narration and SFX pipeline with updated voiceover.
    base.SCENES=SCENES
    base.WORK=WORK
    soundtrack=base.audio_track(WORK)
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    args=[ffmpeg,'-y','-loglevel','error','-nostats','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(IN_FPS),'-i','-','-i',str(soundtrack),'-vf',f'fps={OUT_FPS},scale=3840:2160:flags=lanczos,format=yuv420p','-t','165','-c:v','libx264','-preset','fast','-threads','6','-crf','19','-profile:v','high','-level:v','5.1','-c:a','aac','-b:a','192k','-ar',str(base.RATE),'-movflags','+faststart',str(FINAL)]
    proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        for s in SCENES:
            src=images[s['kind']]
            for frame_i in range(s['dur']*IN_FPS):
                t=frame_i/IN_FPS
                proc.stdin.write(make_frame(s,src,t,s['start']+1).tobytes())
        proc.stdin.close()
        err=proc.stderr.read().decode('utf-8','replace'); code=proc.wait()
        if code: raise RuntimeError(err[-3000:])
    except Exception:
        if proc.poll() is None: proc.kill()
        raise
    transcript=['MINE SAFETY EARLY WARNING SYSTEM — REALISTIC CGI CONCEPT FILM','Duration: 02:45 | 3840×2160 | 24 fps','Persistent note: CONCEPT VISUALIZATION · SYNTHETIC DATA · NOT FIELD VALIDATED','']
    for s in SCENES: transcript.extend([f"{s['start']//60:02d}:{s['start']%60:02d} — {s['title']}",s['voice'],''])
    (ROOT/'demo'/'REALISTIC_DOCUMENTARY_TRANSCRIPT.txt').write_text('\n'.join(transcript),encoding='utf-8')
    shutil.rmtree(WORK)
    print(f'Created {FINAL} ({FINAL.stat().st_size:,} bytes); 165 s; 3840x2160; 24 fps')

if __name__=='__main__': main()
