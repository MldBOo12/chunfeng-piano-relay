"""Prepare three variations from their engraved source and the approved film project."""
from align import Score, BASE, audio, features, RATE
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path
import base64, json, math, re, shutil, sys
import numpy as np
import mido
from PIL import Image, ImageDraw, ImageFilter, ImageOps

SOURCE=Path('/workspace/Daylight/制作')
REFS=BASE/'refs'
ORIG_HEAD=.42
STYLES=[
 (63,35,.996,.96,.008,81,'轻触和留白，旋律贴着气息走'),
 (74,55,.92,.89,.003,53,'两手对话，低音保持清晰'),
 (76,47,.84,.80,.004,38,'跳音轻巧，连句保留歌唱性'),
 (82,56,1.01,.98,.013,92,'长句歌唱，顺着和声渐强'),
 (68,44,1.02,1.01,.009,96,'柔和触键，让和声泛开'),
 (80,47,1.03,.95,.017,91,'右手自由伸缩，左手稳住拍点'),
 (75,53,.997,.94,.009,85,'长乐句和伴奏像两个人对话'),
 (96,77,.95,.95,.004,88,'强弱对照，双手重击重拍'),
 (89,64,.98,.91,.009,91,'分解和弦和八度推高声部'),
 (82,62,1.015,.99,.013,96,'钟声般的低音托住宽广旋律')
]
TASKS={
 '974953': {
   'title':'千本桜','artist':'黒うさP feat. 初音ミク','origin':'alt-0.mp3',
   'credit':'dylanf 制谱','source':'https://www.gangqinpu.com/cchtml/974953.htm',
   'sheetkey':'Dm','starts':(32,40,48,56,64,72,88,105,125,145),'hits':(109,121),
   'art':'cover.jpg','music':'初音ミク原版','source_cut':32.02,'source_tail':.04,
   'story':'从 2011 年的初音ミク投稿，到玩家熟悉的音游曲目，《千本桜》用疾行的拍点和一再涌回的副歌，把古典图景与现代词汇挤在同一首歌里。这次让日文与中文逐句出现，再让十种触键追着旋律跑。',
   'theme':('#efabbf','#f6c18d')
 },
 '1150561': {
   'title':'你看，天黑了','artist':'宝藏男孩','origin':'qq-program.m4a',
   'credit':'QuinniAYE 钢琴谱','source':'https://www.gangqinpu.com/cchtml/1150561.htm',
   'sheetkey':'Dm','starts':(5,10,16,20,27,32,40,48,58,72),'hits':(49,53),
   'art':'find-qqcover','music':'宝藏男孩 · 交响乐版','source_cut':12.19,'source_tail':.28,
   'story':'宝藏男孩的交响乐版以反复出现的四音动机铺开。按 QuinniAYE 的谱，把不断堆叠的织体交给不同触键，直至重击像天色一下落下，尾段再把力道收回。',
   'theme':('#a3bbeb','#e3b18c')
 },
 '1216019': {
   'title':'牵丝戏纯享曲','artist':'堂前燕.','origin':'exact-outer.mp3',
   'credit':'Cuppix 钢琴谱','source':'https://www.gangqinpu.com/cchtml/1216019.htm',
   'sheetkey':'G','starts':(5,9,17,25,32,40,48,57,65,73),'hits':(58,61),
   'art':'search-qq-original-cover','music':'堂前燕. · 纯享曲','source_cut':12.78,'source_tail':.22,
   'story':'《牵丝戏》的意象来自牵线傀儡与操偶人。这里用《万事入歌吹》收录的堂前燕 remix 起笔，接进 Cuppix 的钢琴谱，把丝线、木偶和昏黄的戏台留在画面里。',
   'release':'https://music.163.com/song?id=3390184114',
   'theme':('#edcba5','#d293a0')
 }
}

def crop_cast():
    out=REFS/'cast'
    out.mkdir(exist_ok=True)
    art=Image.open(REFS/'prior.jpg').convert('RGBA')
    x,y=700,2485
    tile=art.crop((x-139,y-139,x+139,y+139))
    mask=Image.new('L',(278,278))
    ImageDraw.Draw(mask).ellipse((1,1,276,276),fill=255)
    tile.putalpha(mask)
    tile.resize((220,220),Image.Resampling.LANCZOS).save(out/'avatar-0.png')
    # Reuse Schubert's head from the approved render. The torso and hands keep
    # the reference rig's split-arm geometry and calibrated pivots.
    frame=Image.open(REFS/'prior-frame.png').convert('RGBA')
    original=Image.open(SOURCE/'public/cast-0-body.png').convert('RGBA')
    head=frame.crop((82,665,243,816))
    poly=[(5,79),(13,55),(19,45),(26,29),(43,16),(57,8),(78,2),(104,9),
          (131,24),(147,46),(151,60),(150,75),(146,95),(130,112),(115,127),
          (101,136),(84,136),(68,128),(65,114),(46,107),(30,100),(18,94)]
    matte=Image.new('L',head.size)
    ImageDraw.Draw(matte).polygon(poly,fill=255)
    head.putalpha(matte.filter(ImageFilter.GaussianBlur(.7)))
    w,h=original.size
    arr=np.array(original)
    arr[:int(h*.42),:,3]=0
    # Warm the existing frock coat, palms and cuffs stay unaltered.
    coat=(arr[:,:,0]<110)&(arr[:,:,1]>arr[:,:,0]*.76)&(arr[:,:,2]<115)&(arr[:,:,3]>0)
    arr[coat,:3]=(arr[coat,:3]*np.array([.82,.70,.86])).astype('uint8')
    new=Image.fromarray(arr)
    new.alpha_composite(head.resize((round(w*.76),int(h*.48)),Image.Resampling.LANCZOS),(0,-2))
    new.save(out/'cast-0-body.png')
    for which in ('rear','front'):
        img=Image.open(SOURCE/f'public/zang-hua-arms-v2/cast-0-{which}.png').convert('RGBA')
        arr=np.array(img)
        coat=(arr[:,:,0]<111)&(arr[:,:,1]>arr[:,:,0]*.73)&(arr[:,:,2]<115)&(arr[:,:,3]>0)
        arr[coat,:3]=(arr[coat,:3]*np.array([.82,.70,.86])).astype('uint8')
        Image.fromarray(arr).save(out/f'cast-0-{which}.png')
    return out

def clip_lead(folder, conf):
    # Keep fade-in material except true silence (threshold measured across 25 ms).
    raw=audio(folder/conf['origin'],4)
    strength=(raw[:len(raw)//400*400].reshape(-1,400)**2).mean(axis=1)**.5
    usable=np.flatnonzero(strength>max(.0013,.018*strength.max()))
    return max(0.,usable[0]*.025-.035)

def melody_opening(folder, conf, end, trim):
    # Piano key animation during an opening whose orchestration predates the
    # first bar of the piano chart. Use pitch salience from the listened clip.
    wave=audio(folder/conf['origin'],end+.2)
    _,energy=features(wave)
    obs=[]
    prior=(-1,-1)
    for frame in range(round(trim/.02),round(end/.02),3):
        a=energy[frame]
        peaks=(a>=np.r_[0,a[:-1]])&(a>=np.r_[a[1:],0])
        b=np.where(peaks,a,0.)
        n=int(np.argmax(b[:27])+32)
        m=int(np.argmax(b[27:50])+59)
        for hand,key in [(1,n),(0,m)]:
            if key==prior[hand] or b[key-32]<a.max()*.21:
                continue
            t=ORIG_HEAD+frame*.02-trim
            obs.append([t,min(t+.20,ORIG_HEAD+end-trim),key,62 if hand==0 else 44,hand,0,-1,t+.20])
        prior=(m,n)
    return obs

def make_timing(folder, tag, conf):
    score=Score(folder/'midi.json')
    n_bars=len(score.bars)
    scale=85/154 if tag=='974953' else 1.0
    first=conf['starts'][0]-1
    starttick=score.bars[first][0]
    shift=1 if tag=='1216019' else 0
    trim=clip_lead(folder,conf)
    anchor=ORIG_HEAD+conf['source_cut']-trim
    if tag=='1150561':
        scale=conf['source_cut']/score.secs(starttick)
    if tag=='1216019':
        scale=79/80
    offset=anchor-score.secs(starttick)*scale
    positions=[offset+score.secs(tick)*scale for tick,_,_ in score.bars]
    last_tick=score.bars[-1][0]+score.bars[-1][2]
    end=offset+score.secs(last_tick)*scale
    duration=math.ceil((end+3.38)*60)/60
    starts=[b-1 for b in conf['starts']]
    # The original instrument replaces the score's extra introduction, so the
    # aligned portion enters on the real first vocal downbeat.
    start_index=next((i for i,x in enumerate(positions) if x>=ORIG_HEAD-.9),0)
    if tag=='1216019':
        start_index=0
    hits=[positions[b-1] for b in conf['hits']]
    hit_ticks=[score.bars[b-1][0] for b in conf['hits']]
    stack=defaultdict(list)
    for tick,fin,key,v,hand,index in score.notes:
        if index>=start_index:stack[tick,hand].append(key)
    notes=[]
    for tick,fin,key,v,hand,i in score.notes:
        onset=offset+score.secs(tick)*scale
        if i<start_index or onset<ORIG_HEAD-.012:
            continue
        j=bisect_right(starts,i)-1
        right,left,rg,lg,rubato,depth,_=STYLES[max(j,0)]
        bt,printed,count=score.bars[i]
        step=(tick-bt)/480
        span=positions[i+1]-positions[i] if i<n_bars-1 else end-positions[i]
        pitches=sorted(set(stack[tick,hand]))
        k=pitches.index(key)
        top=key==pitches[-1]
        role=0. if j<0 else (lg if hand else rg)
        spread=rubato*math.sin(i*1.15+step*1.73)*(1. if hand==0 else .24) if step>.08 and j>=0 else 0.
        if j in (4,5,8,9) and len(pitches)>2:
            spread+=.008*k
        if j<0: spread=0.
        position=min(end,offset+score.secs(fin)*scale)
        gate=.99 if fin-tick>520 or j<0 else role
        velocity=(left if hand else right)+(.66*(v-69) if j>=0 else .28*(v-69))
        velocity+=(2.4*math.cos(step*math.pi)+3.*math.sin((i%8+step/4)*math.pi/4))
        velocity+=(5 if top else -6) if not hand else (2 if k==0 else -3)
        if j==7 and tick in hit_ticks:
            velocity=max(110,velocity+19)
        if j==8 and not hand and top and step<.05:
            velocity+=4
        if j==9:
            velocity-=min(16,max(0,(i-(n_bars-6))*2.6))
        at=max(ORIG_HEAD,onset+spread)
        off=min(end,at+max(.035,(position-onset)*gate))
        notes.append([at,off,key+shift,round(np.clip(velocity,24,122)),hand,i+1,j,position])
    if min(n[0] for n in notes) > 1.5:
        notes+=melody_opening(folder,conf,min(conf['source_cut'],min(n[0] for n in notes)-ORIG_HEAD+.025),trim)
    # Reinforce the two visible slams with their printed bass pitch, in octaves
    # only where the score left space. Keep the lead attacks and pitches intact.
    for hit in hits:
        row=[n for n in notes if abs(n[0]-hit)<.03 and n[4]==1]
        e=min(row,key=lambda n:n[2]) if row else None
        if e is not None:
            low=e[2]-12
            if low>=21 and all(n[2]!=low for n in row):
                notes.append([hit,hit+.36,low,116,1,e[5],7,hit+.36])
    notes.sort()
    last={}
    for n in notes:
        k=(n[2],n[6] != -1)
        if k in last:
            old=last[k]
            if n[0]-old[0]<.007:
                old[1]=max(old[1],n[1])
                old[3]=max(old[3],n[3])
                n[1]=n[0]
                continue
            old[1]=min(old[1],n[0]-.002)
        last[k]=n
    notes=[e for e in notes if e[1]>e[0]+.006]
    pedal=[]
    for i in range(first,n_bars):
        on=positions[i]
        after=positions[i+1] if i+1<n_bars else end
        j=bisect_right(starts,i)-1
        depth=STYLES[j][5]
        intervals=[0.,.5] if after-on>2 else [0.]
        for at in intervals:
            local=on+(after-on)*at
            pedal.append([max(0.,local-.022),0])
            if depth>=64:
                pedal.append([local+.031,depth])
    pedal.append([end+.38,0])
    p=json.loads((SOURCE/'public/timing.json').read_text())
    artists=p['sections']
    artists[6].update(name='舒伯特',school='早期浪漫主义',example='《即兴曲》D.899',color='#f4ae82',left='#bc7e5b')
    completed=[]
    for j,artist in enumerate(artists):
        i=starts[j]
        final=starts[j+1]-1 if j<9 else n_bars-1
        completed.append(dict(artist,start=score.bars[i][1],end=score.bars[final][1],touch=STYLES[j][6]))
    opening=dict(p['opening'],name='原版片头',school=conf['music'],touch='',example='')
    switch=[positions[b] for b in starts]
    if tag=='974953':first_display=[ORIG_HEAD]+[v for v in positions [start_index:] if v>ORIG_HEAD+.1]
    elif tag=='1216019':first_display=positions
    else:first_display=positions
    stage=dict(intro=ORIG_HEAD,notes=notes,pedal=pedal,markers=first_display,
      sections=completed,opening=opening,switches=switch,hits=hits,scoreEnd=end,duration=duration,
      fps=60,roster=[.36+.238*i for i in range(10)],title=conf['title'],trim=trim,
      sourceCut=conf['source_cut'],sourceTail=conf['source_tail'],climax=[switch[7],switch[9]],
      printedBars=[m for _,m,_ in score.bars[start_index:]],theme=conf['theme'])
    for j in range(10):
        q=[n for n in notes if n[6]==j]
        assert {n[4] for n in q}=={0,1}, (tag,j)
    assert switch[0]>5 and np.all(np.diff(switch)>0)
    assert all(21<=n[2]<=108 for n in notes)
    assert switch[7]<=min(hits)<max(hits)<switch[8]
    return stage

def subtitle_data(folder, timing, tag):
    if tag!='974953':return []
    src=(folder/'208428545.krc').read_text()
    translation=re.search(r'\[language:([^\]]+)\]',src)[1]
    lines=next(x['lyricContent'] for x in json.loads(base64.b64decode(translation))['content'] if x['type']==1)
    words=re.findall(r'^\[(\d+),(\d+)\](.+)$',src,re.M)
    shift=timing['intro']-timing['trim']
    cues=[]
    for k,((on,dur,japanese), chinese) in enumerate(zip(words,lines)):
        if not chinese[0].strip():continue
        cue=re.sub(r'<[^>]+>','',japanese).strip()
        start=int(on)/1000+shift
        stop=min(timing['scoreEnd'],start+int(dur)/1000)
        if stop<=start:continue
        # The released recording sets the lyric timing. The piano follows the
        # same 154 bpm grid; the score repeats preserve the second verse.
        cues.append(dict(start=start,end=stop,english=cue,chinese=chinese[0],last=False))
    for p,n in zip(cues,cues[1:]):p['end']=min(p['end'],n['start']-.02)
    return cues

def save_midi(path, timing, conf):
    m=mido.MidiFile(ticks_per_beat=1920,charset='utf-8')
    header=m.add_track(conf['title'])
    header.append(mido.MetaMessage('set_tempo',tempo=1000000))
    header.append(mido.MetaMessage('key_signature',key=conf['sheetkey']))
    header.append(mido.MetaMessage('time_signature',numerator=4,denominator=4))
    for a,t in zip(timing['sections'],timing['switches']):
        # SMF markers require a single-byte encoding.
        latin=['Satie','Bach','Mozart','Tchaikovsky','Debussy','Chopin','Schubert','Beethoven','Liszt','Rachmaninoff']
        break
    previous=0
    for a,t in zip(latin,timing['switches']):
        t=round(t*1920)
        header.append(mido.MetaMessage('marker',text=a,time=t-previous))
        previous=t
    piano=m.add_track('YDP Grand Piano')
    piano.append(mido.Message('program_change',program=0))
    messages=[(t,1,mido.Message('control_change',control=64,value=depth)) for t,depth in timing['pedal']]
    for at,end,pitch,v,*_ in timing['notes']:
        messages.append((at,2,mido.Message('note_on',note=pitch,velocity=v)))
        messages.append((end,0,mido.Message('note_off',note=pitch,velocity=0)))
    previous=0
    for at,_,msg in sorted(messages,key=lambda x:x[:2]):
        t=round(at*1920)
        piano.append(msg.copy(time=t-previous))
        previous=t
    m.save(path)

def initialize(tag, cast):
    conf=TASKS[tag]
    r=REFS/tag
    project=BASE/tag/'制作'
    delivery=project.parent/'交付'
    delivery.mkdir(parents=True,exist_ok=True)
    files=['checks','notefall','production','public','video','revision']
    for name in files:
        if name=="notefall" and (project/name/"node_modules").is_symlink(): (project/name/"node_modules").unlink()
        shutil.copytree(SOURCE/name,project/name,dirs_exist_ok=True,symlinks=True)
    for name in ['package.json','render_audio.py']:
        shutil.copy2(SOURCE/name,project/name)
    if not (project/'node_modules').exists(): (project/'node_modules').symlink_to(SOURCE/'node_modules')
    (project/'render').mkdir(exist_ok=True)
    for n in ['transition-motion.json','shaft-motion.json']:
        shutil.copy2(SOURCE/'render'/n,project/'render'/n)
    for fn in ['avatar-0.png','cast-0-body.png']:
        shutil.copy2(cast/fn,project/'public'/fn)
    for fn in ['cast-0-rear.png','cast-0-front.png']:
        shutil.copy2(cast/fn,project/'public/zang-hua-arms-v2'/fn)
    data=make_timing(r,tag,conf)
    payload=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    for f in ('public/timing.json','notefall/public/sacred-timing.json'):
        (project/f).write_text(payload)
    (project/'revision/lyrics-aligned.json').write_text(json.dumps(subtitle_data(r,data,tag),ensure_ascii=False))
    title=conf['title']
    save_midi(delivery/f'{title}-十位大师-演奏.mid',data,conf)
    cover=ImageOps.fit(Image.open(r/conf['art']).convert('RGB'),(1000,1000),Image.Resampling.LANCZOS)
    cover.save(project/'public/take-release.jpg',quality=96,subsampling=0)
    background=ImageOps.fit(Image.open(r/'background.png').convert('RGB'),(1080,1920),Image.Resampling.LANCZOS)
    for f in ('public/secret-room.jpg','notefall/public/sacred-room.jpg'):
        background.save(project/f,quality=95,subsampling=0)
    p=project/'notefall/vite.config.ts'
    p.write_text(p.read_text().replace('export default defineConfig({','export default defineConfig({\n  cacheDir: process.env.RELAY_VITE_CACHE,'))
    p=project/'render_audio.py'
    p.write_text(p.read_text().replace("BASE=ROOT.parent.parent/'Sacred-Play-Secret-Place-Approved'","BASE=Path('/workspace/Sacred-Play-Secret-Place-Approved')").replace('for at,end,pitch,velocity,*_ in data[\'notes\']:',"for at,end,pitch,velocity,hand,bar,chapter,visual_end in data['notes']:\n        if chapter < 0:\n            continue"))
    p=project/'video/Film.tsx'
    (project/'video/Film.tsx').write_text(p.read_text().replace('Daylight',title).replace('Seredris',conf['artist']).replace('十位大师，谁弹得最入心？','十位大师钢琴接力').replace('十位大师接力 · 全曲','十位大师钢琴接力').replace('position:\'absolute\',inset:0,width:\'100%\',height:\'100%\',objectFit:\'cover\',objectPosition:\'center 57%\',opacity:.76,filter:\'blur(5px)\',transform:\'scale(1.025)\'','position:\'absolute\',inset:0,width:\'100%\',height:\'100%\',objectFit:\'cover\',objectPosition:\'center 57%\',opacity:.88'))
    for fn in ('production/render.mjs','production/render_take.sh'):
        p=project/fn
        p.write_text(p.read_text().replace('Daylight',title))
    p=project/'production/composite_revision.py'
    p.write_text(p.read_text().replace('Daylight',title).replace('Seredris · 2019',conf['artist']).replace("self.release_name=skia.Font(serif,40)","self.release_name=skia.Font(cjk,40)").replace("self.english_lyric=skia.Font(serif,39)","self.english_lyric=skia.Font(cjk,36)").replace("self.chinese_lyric=skia.Font(cjk,27)","self.chinese_lyric=skia.Font(cjk,25)\n        self.watermark_font=skia.Font(cjk,25)").replace("roster=1.-smooth((t-7.15)/1.03)","roster=1.-smooth((t-2.83)/.37)").replace("cover_opacity=(1.-smooth((t-2.43)/.85))*.98","cover_opacity=smooth((t-2.94)/.42)*(1.-smooth((t-5.32)/.55))*.98").replace("        self.line(x1,y+9,x1+max_length*q,y+9,2,rgba(artist['color'],.50*header_visibility))\n","").replace("        self.subtitle(t)","        self.subtitle(t)\n        wx=50+780*(.5-.5*math.cos(t*.137))\n        wy=116+1610*(.5-.5*math.cos(t*.104+.82))\n        self.text('春风吹',wx+1,wy+1,self.watermark_font,rgba('#101326',.16))\n        self.text('春风吹',wx,wy,self.watermark_font,rgba('#eef4fa',.16))").replace("            self.draw(self.piano,piano_x,piano_y,223,246", "            shock=sum(math.exp(-15*(t-hit))*math.sin((t-hit)*76)*7 for hit in DATA['hits'] if 0<=t-hit<.34)\n            self.draw(self.piano,piano_x+shock,piano_y+shock*.5,223,246").replace("angle-=strike_angle*(lift+rebound)-impact*.9","angle-=strike_angle*(lift+rebound)-impact*6.8").replace("2.3*impact-2.2*lift","5.5*impact-3.6*lift"))
    publish=delivery/f'{title}-抖音文案.txt'
    publish.write_text(f'{title}｜十位大师钢琴接力\n\n{conf["story"]}\n\n片头｜{conf["music"]}\n钢琴谱｜{conf["credit"]}\n{conf["source"]}\n\nYDP Grand Piano by Roberto / FreePats，Zenph Studios 为 OLPC 录制的 Yamaha Disklavier Pro 采样，CC BY 3.0。\nhttps://freepats.zenvoid.org/Piano/acoustic-grand-piano.html\n\n#春风吹 #十位大师钢琴接力 #钢琴 #{title.replace("，","")}\n')
    print(tag,title,'duration',round(data['duration'],3),'opening',round(data['switches'][0],3),'first note',round(data['notes'][0][0],3),'strike',data['hits'],len(data['notes']),flush=True)

if __name__=='__main__':
    cast=crop_cast()
    for tag in sys.argv[1:] or list(TASKS):
        initialize(tag,cast)
