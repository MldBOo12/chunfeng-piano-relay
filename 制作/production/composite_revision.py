"""Composite the approved Notefall stage, Remotion HUD, and calibrated chibi poses."""

from bisect import bisect_right
from pathlib import Path
import argparse
import ctypes
import json
import math
import sys
import time
import subprocess

import numpy as np

import skia


ROOT=Path(__file__).resolve().parents[1]
W,H=1080,1920
DATA=json.loads((ROOT/'public/timing.json').read_text())
FPS=60
TOTAL=round(DATA['duration']*FPS)
PITCH_MIN=min(n[2] for n in DATA['notes'])
PITCH_MAX=max(n[2] for n in DATA['notes'])
BODY_ACCENT=(1.0,1.8,2.1,2.4,1.5,2.3,2.7,4.0,3.4,2.6)
SAMPLING=skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kNone)
RGBA=skia.ColorType.kRGBA_8888_ColorType

def image(path):
    r=skia.Image.open(str(path))
    if r is None:
        raise RuntimeError(f'Could not load artwork {path}')
    return r

def smooth(value):
    t=max(0.,min(1.,value))
    return t*t*(3.-2.*t)

def rgba(hex_string,alpha=1):
    return skia.ColorSetARGB(round(255*alpha),*bytes.fromhex(hex_string.lstrip("#")))

def rectangle(x,y,w,h):
    return skia.Rect.MakeXYWH(x,y,w,h)

def display(seconds):
    t=max(0,int(seconds))
    return f'{t//60}:{t%60:02d}'

class Film:
    def __init__(self, visual_v2=False, beethoven_strike=False):
        self.visual_v2=visual_v2
        self.beethoven_strike=beethoven_strike
        self.screen=skia.Surface(W,H)
        self.canvas=self.screen.getCanvas()
        self.public=ROOT/'public'
        self.character=[DATA['opening'],*DATA['sections']]
        self.sprites=[]
        self.cutout=[]
        arms=self.public/'zang-hua-arms-v2' if visual_v2 else self.public
        for j in range(10):
            self.sprites.append([image(arms/f'cast-{j}-rear.png'),
                                 image(self.public/f'cast-{j}-body.png'),
                                 image(arms/f'cast-{j}-front.png')])
            self.cutout.append(image(self.public/f'avatar-{j}.png'))
        if visual_v2:
            self.release_art=image(self.public/'take-release.jpg')
            self.transition_motion=json.loads((ROOT/'render/transition-motion.json').read_text())
            self.shaft_motion=json.loads((ROOT/'render/shaft-motion.json').read_text())
            self.light_peaks=[*DATA['hits'], DATA['climax'][0]+9.8, DATA['climax'][1]-4.3]
        self.rig=json.loads((ROOT/'revision/calibrated-rigs.json').read_text())
        self.lyrics=json.loads((ROOT/'revision/lyrics-aligned.json').read_text())
        self.lyric_starts=[line['start'] for line in self.lyrics]
        self.piano=image(self.public/'upper-piano.png')
        atlas=image(ROOT/'render/HUD-atlas.png')
        self.header=atlas.makeSubset(skia.IRect.MakeXYWH(0,0,W,294))
        self.question=atlas.makeSubset(skia.IRect.MakeXYWH(0,297,W,78))
        self.labels=[atlas.makeSubset(skia.IRect.MakeXYWH(0,380+j*148,W,144)) for j in range(11)]
        self.outro=atlas.makeSubset(skia.IRect.MakeXYWH(0,2025,W,257))
        self.notes=DATA['notes']
        self.stamps=[e[0] for e in self.notes]
        self.entrance=DATA['switches']
        self.total=DATA['scoreEnd']-DATA['intro']
        cjk=skia.Typeface.MakeFromFile('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',2)
        serif=skia.Typeface('DejaVu Serif')
        self.sans=skia.Font(cjk,21)
        self.serif=skia.Font(serif,22)
        self.names_font=skia.Font(cjk,24)
        self.release_name=skia.Font(cjk,40)
        self.english_lyric=skia.Font(cjk,36)
        self.chinese_lyric=skia.Font(cjk,25)
        self.watermark_font=skia.Font(cjk,25)
    def draw(self, img, x, y, w=None, h=None, opacity=1, angle=0, pivot=None, stretch=1.):
        if opacity<.002:return
        w=w or img.width()
        h=h or img.height()
        paint=skia.Paint(AntiAlias=True)
        paint.setAlphaf(min(1,opacity))
        if angle or stretch!=1.:
            self.canvas.save()
            if stretch!=1.:
                px,py=pivot
                self.canvas.translate(px,py)
                self.canvas.scale(stretch,1.)
                self.canvas.translate(-px,-py)
            self.canvas.rotate(angle,*pivot)
        self.canvas.drawImageRect(img, rectangle(x,y,w,h),SAMPLING,paint)
        if angle or stretch!=1.:
            self.canvas.restore()

    def line(self,x0,y0,x1,y1,width,fill):
        p=skia.Paint(Color=fill,StrokeWidth=width,AntiAlias=True)
        self.canvas.drawLine(x0,y0,x1,y1,p)

    def text(self,text,x,y,font,fill,anchor=False):
        if anchor:
            x-=font.measureText(text)
        self.canvas.drawString(text,x,y,font,skia.Paint(AntiAlias=True,Color=fill))

    def chapter_label(self, index, y, opacity):
        if index != 0 or not self.visual_v2:
            self.draw(self.labels[index],0,y,opacity=opacity)
            return
        if opacity<.002:
            return
        bounds=rectangle(75,y,107,107)
        rounded=skia.RRect.MakeRectXY(bounds,13,13)
        canvas=self.canvas
        canvas.save()
        canvas.clipRRect(rounded,True)
        self.draw(self.release_art,75,y,107,107,opacity)
        canvas.restore()
        canvas.drawRRect(rounded,skia.Paint(AntiAlias=True,Color=rgba('#d7c5aa',opacity*.8),
                                           Style=skia.Paint.kStroke_Style,StrokeWidth=1.7))
        self.text(DATA['title'],205,y+41,self.release_name,rgba('#f9ecd8',opacity))
        self.text(DATA['opening']['school'],207,y+78,self.sans,rgba('#d9dbe7',opacity*.9))

    def piano_position(self, index):
        rig=self.rig[index]
        k=350/rig['height']
        fx,fy=rig['frontTip']
        _,ry=rig['rearTip']
        # Put both fingertip targets above the prop's shared perspective keybed.
        return 76+fx*k-65, 668+(fy+ry)*k/2-115

    def pose(self,index,opacity,t,fade,piano_x,piano_y):
        artist=self.character[index]
        i=artist['sprite']
        if i<0 or opacity<.002:
            return
        rig=self.rig[i]
        h=350
        k=h/rig['height']
        w=k*rig['width']
        x=76-8*(1-opacity)
        y=668+5*(1-opacity)
        contact=[0.,0.]
        pitch_sum=[0.,0.]
        pitch_weight=[0.,0.]
        cursor=bisect_right(self.stamps,t)
        # Nearby MIDI events drive each wrist. Simultaneous notes use a
        # velocity-weighted chord center on the perspective keyboard.
        for note in self.notes[max(0,cursor-36):bisect_right(self.stamps,t+.07)]:
            at,end,pitch,velocity,hand,_,chapter,_=note
            if chapter!=index-1:
                continue
            age=t-at
            if age>.23 and t>end:
                continue
            if age<0:
                amount=.34*smooth(1+age/.07)
            else:
                amount=max(.43 if t<end else 0.,math.exp(-10*age))
                contact[hand]=max(contact[hand],amount*(.78+velocity/510))
            weight=amount**2*(.5+velocity/127)
            pitch_sum[hand]+=pitch*weight
            pitch_weight[hand]+=weight
        lift=0.
        rebound=0.
        impact=0.
        if i==4:
            for hit in DATA['hits']:
                dt=t-hit
                if self.beethoven_strike:
                    if -.47<dt<0:
                        lift=max(lift,smooth((dt+.47)/.29)*(1-smooth((dt+.105)/.105)))
                    if 0<=dt<.24:
                        impact=max(impact,max(0.,1-dt/.080))
                        rebound=max(rebound,.33*math.sin(math.pi*dt/.24)*math.exp(-3*dt))
                else:
                    if -.34<dt<-.055:
                        lift=max(lift,smooth((dt+.34)/.23)*(1-smooth((dt+.12)/.065)))
                    if 0<=dt<.19:
                        impact=max(impact,max(0.,1-dt/.065))
                        rebound=max(rebound,.20*math.sin(math.pi*min(1.,dt/.19))*math.exp(-4*dt))
        px=x+rig['axisX']*w
        def place_hand(name, hand, depth, strike_angle):
            fx,fy=rig[f'{name}Tip']
            x_tip=x+fx*k
            y_tip=y+fy*k
            py=y+h*rig[f'{name}Y']
            raw_x,raw_y=x_tip-px,y_tip-py
            reach=math.hypot(raw_x,raw_y)
            rest_x=72 if hand==0 else 54
            midi_x=rest_x
            if pitch_weight[hand]>.012:
                pitch=pitch_sum[hand]/pitch_weight[hand]
                midi_x=34+76*(pitch-PITCH_MIN)/(PITCH_MAX-PITCH_MIN)
                midi_x=rest_x+(midi_x-rest_x)*min(1.,pitch_weight[hand]*2.9)
            target_x=piano_x+midi_x
            hover=5.4*(1.-min(1.,contact[hand]))
            target_y=piano_y+104+.21*(target_x-piano_x-29)+depth-hover
            angle=math.degrees(math.asin(max(-.96,min(.96,(target_y-py)/reach)))-math.atan2(raw_y,raw_x))
            theta=math.radians(angle)
            solved_x=px+raw_x*math.cos(theta)-raw_y*math.sin(theta)
            # Stretch horizontally around the shoulder pivot, so the sleeve
            # follows the key without separating from the body at the seam.
            stretch=max(.76,min(1.22,(target_x-px)/max(9.,solved_x-px)))
            angle-=strike_angle*(lift+rebound)-impact*6.8
            return angle,(px,py),stretch

        fa,fp,front_stretch=place_hand('front',0,3.8,35. if self.beethoven_strike else 22.)
        ra,rp,rear_stretch=place_hand('rear',1,-4.3,29. if self.beethoven_strike else 17.)
        a=opacity*(1.-fade*.83)
        rear,body,front=self.sprites[i]
        self.draw(rear,x,y,w,h,a,ra,rp,rear_stretch)
        body_angle=.34*(.53*contact[0]+.47*contact[1])*BODY_ACCENT[index-1]-.45*lift
        if self.beethoven_strike and i==4:
            body_angle+=5.5*impact-3.6*lift
        self.draw(body,x,y,w,h,a,body_angle,(px,y+h*.68))
        self.draw(front,x,y,w,h,a,fa,fp,front_stretch)

    def subtitle(self,t):
        i=bisect_right(self.lyric_starts,t)-1
        if i<0:
            return
        line=self.lyrics[i]
        if t>=line['end']:
            return
        alpha=smooth((t-line['start'])/.23)*smooth((line['end']-t)/(.82 if line['last'] else .28))
        if alpha<.005:
            return
        e=line['english']
        z=line['chinese']
        y=360+6*(1-alpha)
        ew=self.english_lyric.measureText(e)
        zw=self.chinese_lyric.measureText(z)
        w=max(ew,zw)+58
        shadow=skia.Paint(AntiAlias=True,Color=rgba('#080c1a',alpha*.61))
        self.canvas.drawRoundRect(rectangle((W-w)/2,y-49,w,100),15,15,shadow)
        self.text(e,(W-ew)/2,y,self.english_lyric,rgba('#ef9290' if line['last'] else '#faf0de',alpha))
        self.text(z,(W-zw)/2,y+38,self.chinese_lyric,rgba('#e2a3a0' if line['last'] else '#dce2ee',alpha*.93))

    def petal(self,x,y,size,angle,alpha,color):
        if alpha < .025:
            return
        path=skia.Path()
        path.moveTo(0,-size)
        path.cubicTo(size,-size*.62,size*.71,size*.48,0,size)
        path.cubicTo(-size*.84,size*.37,-size*.52,-size*.56,0,-size)
        canvas=self.canvas
        canvas.save()
        canvas.translate(x,y)
        canvas.rotate(angle)
        canvas.drawPath(path,skia.Paint(AntiAlias=True,Color=rgba(color,alpha)))
        canvas.restore()

    def atmosphere(self,t):
        start,end=DATA['climax']
        phrase_strength=smooth((t-start)/.7)*(1-smooth((t-end+2.)/2.))
        pulse=0.0
        for peak in self.light_peaks:
            index=round((t-peak+.32)*FPS)
            if 0<=index<len(self.shaft_motion):
                strength,drift=self.shaft_motion[index]
                self.light_shaft(strength,drift)
                pulse=max(pulse,strength)
        # Keep the moving details in the side margins.
        for j in range(10+round(8*phrase_strength)):
            u=(t*(.048+j*.002)+j*.167)%1
            x=(61 if j%2==0 else 1014)+43*math.sin(j*3.75+t*.41)
            y=645+900*u
            self.petal(x,y,3+j%4,t*16+j*109,(.19+.13*phrase_strength+.28*pulse)*math.sin(math.pi*u)**.5,
                       '#d4c8f2' if j%2 else '#f4bf9e')

    def light_shaft(self, strength, drift):
        if strength < .01:
            return
        for side in (0,1):
            edge = 0 if side==0 else W
            inward = 1 if side==0 else -1
            top = 550 + 120*drift
            end = 1290 + 130*drift
            ray = skia.Path()
            ray.moveTo(edge,top)
            ray.lineTo(edge+inward*(13+16*drift),top)
            ray.lineTo(edge+inward*120,end)
            ray.lineTo(edge+inward*61,end)
            ray.close()
            fill=skia.GradientShader.MakeLinear(
                [skia.Point(edge,top),skia.Point(edge+inward*100,end)],
                [rgba('#eddeae',0),rgba('#f8e1a5',strength*.24),rgba('#dec577',0)],
                [0,.40,1],skia.TileMode.kClamp)
            self.canvas.drawPath(ray,skia.Paint(Shader=fill,AntiAlias=True))

    def handoff(self,t,previous,incoming):
        if incoming==previous:
            return
        frame=round((t-self.entrance[incoming-1]+.78)*FPS)
        if not 0<=frame<len(self.transition_motion):
            return
        sweep,light,halo,petals=self.transition_motion[frame]
        if light>.002:
            x=118+845*sweep
            left=max(76,x-122)
            right=min(1003,x+122)
            fill=skia.GradientShader.MakeLinear(
                [skia.Point(left,0),skia.Point(right,0)],
                [rgba('#edabc5',0),rgba('#f4d2b0',light*.62),rgba('#edabc5',0)],
                [0,.54,1],skia.TileMode.kClamp)
            self.canvas.drawRect(rectangle(left,577,right-left,6),skia.Paint(Shader=fill))
        if halo>.005:
            color=self.character[incoming]['color']
            ring=skia.Paint(AntiAlias=True,Color=rgba(color,halo*.58),
                            Style=skia.Paint.kStroke_Style,StrokeWidth=2.4)
            self.canvas.drawCircle(126,488,57+12*petals,ring)
        for j in range(8):
            edge=-1 if j%2==0 else 1
            x=(88 if edge==-1 else 1000) - edge*(8+j*3)*petals
            y=530+j*20+petals*(153-j*9)
            self.petal(x,y,5+j%4,(j*41+petals*115)*edge,light*.69,'#e1d291')

    def frame(self,f,stage):
        canvas=self.canvas
        t=f/FPS
        active=bisect_right(self.entrance,t)
        previous=incoming=active
        cross=1.
        for j in (active-1,active):
            if not 0<=j<10:continue
            at=self.entrance[j]
            if at-.78<t<at+.20:
                previous,incoming=j,j+1
                cross=smooth((t-at+.78)/.98)
                break
        artist=self.character[incoming]
        self.draw(stage,0,0,W,H)
        if self.visual_v2:
            self.atmosphere(t)
        # The same backdrop wash keeps the HUD readable during every handoff.
        self.canvas.drawRect(rectangle(0,0,W,675),skia.Paint(Shader=skia.GradientShader.MakeLinear(
            [skia.Point(0,0),skia.Point(0,675)],
            [rgba('#161526',.36),rgba('#161526',0)],[0,1],skia.TileMode.kClamp)))
        fade=smooth((t-DATA['scoreEnd']+2.30)/3.55)
        self.draw(self.header,0,0)
        roster=1.-smooth((t-2.83)/.37)
        if roster>.005:
            for j,v in enumerate(DATA['sections']):
                q=smooth((t-DATA['roster'][j]+.04)/.29)
                a=roster*q
                if a<=.015:
                    continue
                col,row=j%5,j//5
                center=164+188*col
                x=center-52
                y=345+132*row+8*(1-q)
                canvas.drawCircle(center,y+52,53,skia.Paint(AntiAlias=True,Color=rgba('#19263c',a*.9)))
                self.draw(self.cutout[v['sprite']],x,y,104,104,a)
                ring=skia.Paint(AntiAlias=True,Color=rgba(v['color'],a*.8),Style=skia.Paint.kStroke_Style,StrokeWidth=2.)
                canvas.drawCircle(center,y+52,52,ring)
                name=v['name']
                name_width=self.names_font.measureText(name)
                self.text(name,center-name_width/2,y+123,self.names_font,rgba('#101624',a))
                self.text(name,center-name_width/2,y+122,self.names_font,rgba('#fbf1df',a))
        old_name=0. if previous==incoming else 1.-smooth(cross/.40)
        new_name=1. if previous==incoming else smooth((cross-.47)/.51)
        header_visibility=1.-roster
        self.chapter_label(previous,438-9*cross,old_name*header_visibility*(smooth((t-5.50)/.45) if previous==0 else 1.))
        self.chapter_label(incoming,438+10*(1-cross),new_name*header_visibility*(smooth((t-5.50)/.45) if incoming==0 else 1.))
        if self.visual_v2:
            self.handoff(t,previous,incoming)
            cover_opacity=smooth((t-2.94)/.42)*(1.-smooth((t-5.32)/.55))*.98
            if cover_opacity>.002:
                cover=rectangle(431,660,218,218)
                outline=skia.RRect.MakeRectXY(cover,13,13)
                canvas.save()
                canvas.clipRRect(outline,True)
                self.draw(self.release_art,431,660,218,218,cover_opacity)
                canvas.restore()
                canvas.drawRRect(outline,skia.Paint(AntiAlias=True,Color=rgba('#ffcfad',cover_opacity*.72),
                                     Style=skia.Paint.kStroke_Style,StrokeWidth=2))
        self.subtitle(t)
        wx=50+780*(.5-.5*math.cos(t*.137))
        wy=116+1610*(.5-.5*math.cos(t*.104+.82))
        self.text('春风吹',wx+1,wy+1,self.watermark_font,rgba('#101326',.16))
        self.text('春风吹',wx,wy,self.watermark_font,rgba('#eef4fa',.16))
        elapsed=max(0.,t-DATA['intro'])
        a=self.entrance[active-1] if active else DATA['intro']
        b=self.entrance[active] if active<10 else DATA['scoreEnd']
        x1,x2=77,1002
        y=580
        max_length=x2-x1
        fraction=min(1,elapsed/self.total)
        done=x1+max_length*fraction
        self.line(x1,y,x2,y,2,rgba('#798294',.43*header_visibility))
        self.line(x1,y,done,y,3,rgba('#e6c99f',header_visibility))
        for i,second in enumerate(self.entrance):
            x=x1+max_length*((second-DATA['intro'])/self.total)
            canvas.drawCircle(x,y,2.7,skia.Paint(AntiAlias=True,Color=rgba('#f9e5c4' if i<active else '#7f8ba6',header_visibility)))
        q=max(0.,min(1.,(t-a)/(b-a)))
        old_opacity=0. if previous==incoming else 1.-smooth(cross/.51)
        new_opacity=1. if previous==incoming else smooth((cross-.41)/.49)
        orig=self.character[previous]
        i,j=orig['sprite'],artist['sprite']
        if i>=0 or j>=0:
            first=self.piano_position(i if i>=0 else j)
            last=self.piano_position(j if j>=0 else i)
            piano_x=first[0]*(1-cross)+last[0]*cross
            piano_y=first[1]*(1-cross)+last[1]*cross
            shock=sum(math.exp(-15*(t-hit))*math.sin((t-hit)*76)*7 for hit in DATA['hits'] if 0<=t-hit<.34)
            self.draw(self.piano,piano_x+shock,piano_y+shock*.5,223,246,(1.-fade*.86)*(.88 if i>=0 else .88*new_opacity))
            self.pose(previous,old_opacity,t,fade,piano_x,piano_y)
            self.pose(incoming,new_opacity,t,fade,piano_x,piano_y)
        self.text('YDP Grand Piano',74,1717,self.serif,rgba('#d8c09f'))
        self.text(f'{display(min(elapsed,self.total))} / {display(self.total)}',1000,1717,self.serif,rgba('#d8c09f'),True)
        self.line(74,1740,1000,1740,1,rgba('#a99376',.43))
        canvas.drawCircle(83,1767,4.2,skia.Paint(AntiAlias=True,Color=rgba(artist['color'])))
        bars=len(DATA['markers'])
        bar=min(bars,max(1,bisect_right(DATA['markers'],t)))
        measure=f'第 {bar:03d} / {bars} 小节' if t>=DATA['markers'][0] else '原版片头'
        self.text(measure,1000,1776,self.sans,rgba('#c2ccdf'),True)
        self.draw(self.outro,0,681+15*(1-fade),opacity=fade)
        return self.screen.makeImageSnapshot()

class StageBackdrop:
    def __init__(self, width, height):
        if (width,height)!=(720,1280):
            raise ValueError('The backdrop plates require the approved 720 × 1280 stage.')
        self.width,self.height=width,height
        folder=ROOT/'render/zang-hua-v2'
        self.clear=(folder/'original-clear.rgba').read_bytes()
        self.paper=(folder/'new-paper.rgba').read_bytes()
        if len(self.clear)!=width*height*4 or len(self.paper)!=len(self.clear):
            raise ValueError('Backdrop plate size does not match the stage.')
        library=ctypes.CDLL(str(folder/'stage_rebackground.so'))
        self.replace=library.replace_background
        self.replace.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_char_p,
                               ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int]
        self.replace.restype=None
        self.frame=bytearray(len(self.clear))
        self.address=ctypes.addressof(ctypes.c_uint8.from_buffer(self.frame))

    def update(self, pixels):
        self.frame[:]=pixels
        self.replace(self.address,self.clear,self.paper,self.width,self.height,1034,1139)
        return self.frame


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--images',nargs='*',type=float)
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--stop',type=int,default=TOTAL)
    parser.add_argument('--stage')
    parser.add_argument('--stage-still')
    parser.add_argument('--source-frame',type=int,default=0)
    parser.add_argument('--visual-v2',action='store_true')
    parser.add_argument('--no-lyrics',action='store_true')
    parser.add_argument('--beethoven-strike',action='store_true')
    args=parser.parse_args()
    if args.images is not None and not args.stage_still:
        parser.error('--images requires --stage-still')
    if args.images is None and not args.stage:
        parser.error('The approved Notefall video is required via --stage')
    film=Film(args.visual_v2,args.beethoven_strike)
    if args.no_lyrics:
        film.lyrics=[]
        film.lyric_starts=[]
    if args.images is not None:
        foreground=image(args.stage_still) if args.stage_still else None
        for t in args.images:
            f=round(t*FPS)
            snap=film.frame(f,foreground)
            out=skia.Surface(540,960)
            out.getCanvas().drawImageRect(snap,rectangle(0,0,540,960),SAMPLING)
            out.makeImageSnapshot().save(str(ROOT/f'render/revision-proof-{t:.3f}.jpg'),skia.kJPEG,95)
        return
    before=time.monotonic()
    output=sys.stdout.buffer
    decoder=None
    output_pixels=skia.Pixmap()
    stop=min(TOTAL,args.stop)
    if args.stage:
        meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',args.stage]))['streams'][0]
        width,height=meta['width'],meta['height']
        shift=args.source_frame/FPS
        decoder=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(shift),'-i',args.stage,
                                  '-map','0:v:0','-an','-frames:v',str(stop-args.start),
                                  '-filter_threads','1','-f','rawvideo','-pix_fmt','rgba','-'],
                                 stdout=subprocess.PIPE)
        size=width*height*4
        backdrop=None
    for f in range(args.start,stop):
        stage=None
        if decoder:
            pixels=decoder.stdout.read(size)
            if len(pixels)!=size:
                raise RuntimeError(f'Notefall stage ended at frame {f}, expected at least {args.stop} frames.')
            if backdrop is not None:
                pixels=backdrop.update(pixels)
            raw=np.frombuffer(pixels,np.uint8).reshape(height,width,4)
            stage=skia.Image.fromarray(raw,colorType=RGBA,alphaType=skia.AlphaType.kOpaque_AlphaType,copy=False)
        frame=film.frame(f,stage)
        if decoder:
            # Send the native BGRA raster directly. FFmpeg handles BT.709 conversion.
            if not frame.peekPixels(output_pixels):
                raise RuntimeError('Could not read the composited frame.')
            output.write(memoryview(output_pixels).cast('B'))
            output_pixels.reset()
        else:
            output.write(frame.toarray(colorType=RGBA).tobytes())
        del frame
        if (f-args.start)%420==0:
            print(f'{f}/{TOTAL} {time.monotonic()-before:.1f}s',file=sys.stderr,flush=True)
    if decoder:
        decoder.stdout.close()
        if decoder.wait():
            raise RuntimeError('Notefall stage decoder failed.')

if __name__=='__main__':
    main()
