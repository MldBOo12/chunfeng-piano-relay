"""Turn a MIDI performance into the shared audio and picture timeline."""
import argparse
from bisect import bisect_right
from collections import defaultdict
import json
import math
from pathlib import Path
import shutil

import mido
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
CAST = [
    ('萨蒂', '#abc7ff', .77, 1.02, 81, '轻触旋律，留一点空白'),
    ('巴赫', '#b2c6ee', .94, .91, 0, '突出声部之间的对答'),
    ('莫扎特', '#f6d2a0', .99, .78, 0, '轻巧的触键和跳音'),
    ('柴可夫斯基', '#ffcba7', 1.04, 1.02, 92, '旋律连贯，逐句渐强'),
    ('德彪西', '#a5ebdd', .80, 1.02, 96, '柔化低音，保留和声余韵'),
    ('肖邦', '#b7c9ff', .97, 1.02, 91, '托出歌唱性的旋律'),
    ('舒伯特', '#f4ae82', .94, 1.00, 85, '保持长句和温暖的伴奏'),
    ('贝多芬', '#ffb5a1', 1.16, .93, 88, '强弱对照，强调重拍'),
    ('李斯特', '#e6c3ff', 1.11, .96, 91, '渐强中突出高音'),
    ('拉赫玛尼诺夫', '#f5cea7', 1.00, 1.03, 96, '以厚实低音托住旋律'),
]
SPRITES = [8, 2, 3, 1, 7, 5, 0, 4, 6, 9]


def demo_midi(path):
    midi = mido.MidiFile()
    tr = midi.add_track('Original demo')
    pitches = [62, 65, 69, 67, 64, 60, 64, 67, 65, 69, 72, 69]
    for i in range(44):
        pitch = pitches[i % len(pitches)]
        bass = [50, 46, 53, 48][i // 4 % 4]
        tr.append(mido.Message('note_on', note=pitch, velocity=72))
        tr.append(mido.Message('note_on', note=bass, channel=1, velocity=48))
        tr.append(mido.Message('note_off', note=pitch, time=200))
        tr.append(mido.Message('note_off', note=bass, channel=1))
        tr.append(mido.Message('note_off', note=bass, channel=1,time=40))
    midi.save(path)


def read_midi(path):
    midi = mido.MidiFile(path)
    if midi.type == 2:
        raise ValueError('请转成同步的 MIDI 0 或 MIDI 1。')
    stack = defaultdict(list)
    notes, pedal = [], []
    t, tempo = 0., 500000
    for m in mido.merge_tracks(midi.tracks):
        t += mido.tick2second(m.time, midi.ticks_per_beat, tempo)
        if m.type == 'set_tempo':
            tempo = m.tempo
        elif m.type == 'note_on' and m.velocity:
            hand = int(m.note < 60)
            stack[m.channel, m.note].append((t, m.velocity, hand))
        elif m.type in ('note_on', 'note_off') and stack[m.channel, m.note]:
            on, v, hand = stack[m.channel, m.note].pop(0)
            if t > on:
                notes.append((on, t, m.note, v, hand))
        elif m.type == 'control_change' and m.control == 64:
            pedal.append((t, m.value))
    if not notes:
        raise ValueError('MIDI 中没有完整音符。')
    return sorted(notes), pedal


def make_timing(notes, pedal, args):
    lead = .42
    starts = sorted(set(n[0] for n in notes))
    if args.starts:
        switches = [float(x) for x in args.starts.split(',')]
    elif len(starts) >= 11:
        switches = [starts[len(starts)*i//11] for i in range(1, 11)]
    else:
        raise ValueError('需要至少 11 组音符起点，或手动输入十个交棒时间。')
    end = max(n[1] for n in notes)
    if len(switches) != 10 or not all(math.isfinite(x) and 0 <= x < end for x in switches) or switches != sorted(set(switches)):
        raise ValueError('请提供十个递增的 MIDI 秒数，且均早于曲终。')
    targets = [t for t in starts if switches[7] <= t < switches[8]]
    if len(targets) < 2:
        raise ValueError('贝多芬段需要至少两个不同的音符起点。请调整交棒时间。')
    hits = [targets[0], targets[len(targets)//2]]
    if args.hits:
        hits = sorted(set(float(x) for x in args.hits.split(',')))
        if len(hits) != 2 or any(x not in targets for x in hits):
            raise ValueError('两次重击须对应贝多芬段的两个 MIDI 音符起点。')
    markers = [starts[0], *switches]
    events, last = [], {}
    for at, off, pitch, velocity, hand in notes:
        chapter = bisect_right(switches, at)-1
        end_note = off
        if chapter >= 0:
            _, _, gain, gate, _, _ = CAST[chapter]
            velocity = round(velocity*gain + (17 if chapter == 7 and at in hits else 0))
            end_note = min(off + .04, at + (off-at)*gate)
        event = [at+lead, end_note+lead, pitch, min(127,max(1,velocity)), hand,
                 max(1,bisect_right(markers,at)),chapter,off+lead]
        if pitch in last:
            last[pitch][1] = min(last[pitch][1], event[0])
        last[pitch] = event
        events.append(event)
    events = [e for e in events if e[1] > e[0]]
    if pedal:
        sustain = [[t+lead,v] for t,v in pedal]
    else:
        sustain = [[t+lead,0] for t in switches]
        sustain += [[t+lead+.035,CAST[i][4]] for i,t in enumerate(switches)]
    sustain.append([end+lead+.22,0])
    sections = [dict(name=n, sprite=j, color=c, left=c, school='', example='', touch=touch)
                for (n,c,_,_,_,touch),j in zip(CAST,SPRITES)]
    return dict(title=args.title, intro=lead, notes=events, pedal=sorted(sustain),
                has_recording=args.recording, markers=[t+lead for t in markers],
                scoreEnd=end+lead, duration=math.ceil((end+lead+3)*60)/60, fps=60,
                piano_label=args.piano_label, switches=[t+lead for t in switches], hits=[x+lead for x in hits],
                climax=[switches[7]+lead,switches[9]+lead], sections=sections,
                roster=[.35+.238*i for i in range(10)], watermark=args.watermark,
                opening=dict(name='片头',sprite=-1,color='#d9e3fc',left='#98a6be',school=args.opening,touch='',example=''))


def save_midi(path, data):
    midi=mido.MidiFile(ticks_per_beat=1920)
    track=midi.add_track('Piano relay')
    track.append(mido.MetaMessage('set_tempo', tempo=1000000))
    queue=[]
    for at,off,key,v,_,_,_,_ in data['notes']:
        queue.extend([(round(at*1920),2,mido.Message('note_on',note=key,velocity=v)),
                      (round(off*1920),0,mido.Message('note_off',note=key))])
    queue.extend((round(t*1920),1,mido.Message('control_change',control=64,value=v)) for t,v in data['pedal'])
    prev=0
    for t,_,msg in sorted(queue,key=lambda x:x[:2]):
        track.append(msg.copy(time=t-prev))
        prev=t
    midi.save(path)


def artwork(work, timing, font_path, font_index, assets):
    public=work/'public'
    arms=public/'zang-hua-arms-v2'
    arms.mkdir(exist_ok=True)
    font=lambda size: ImageFont.truetype(font_path,size,index=font_index)
    def center(draw,text,y,size,color):
        draw.text((540,y),text,font=font(size),fill=color,anchor='mt')
    for chapter in timing['sections']:
        j,c=chapter['sprite'],chapter['color']
        avatar=Image.new('RGBA',(156,156))
        d=ImageDraw.Draw(avatar)
        d.ellipse((1,1,154,154),fill='#203044',outline=c,width=3)
        d.text((78,75),chapter['name'][0],font=font(65),fill=c,anchor='mm')
        avatar.save(public/f'avatar-{j}.png')
        body=Image.new('RGBA',(240,400))
        d=ImageDraw.Draw(body)
        d.rounded_rectangle((33,132,144,326),radius=31,fill=c)
        d.ellipse((52,53,143,145),fill='#ead3b9',outline='#252936',width=4)
        d.rectangle((46,299,158,323),fill='#273348')
        body.save(public/f'cast-{j}-body.png')
        for name,y in [('rear',212),('front',240)]:
            arm=Image.new('RGBA',body.size)
            d=ImageDraw.Draw(arm)
            d.line([(107,y),(170,y+5),(209,y+12)],fill=c,width=19)
            d.ellipse((198,y+3,217,y+21),fill='#ead3b9')
            arm.save(arms/f'cast-{j}-{name}.png')
    piano=Image.new('RGBA',(223,246))
    d=ImageDraw.Draw(piano)
    d.rounded_rectangle((66,59,213,192),10,fill='#563b32',outline='#aa7c64',width=3)
    d.polygon([(50,106),(211,106),(199,129),(39,129)],fill='#ece6d6')
    piano.save(public/'upper-piano.png')
    cover=Image.new('RGB',(800,800),'#202437')
    d=ImageDraw.Draw(cover)
    d.ellipse((230,180,570,520),outline='#bf9f88',width=6)
    d.text((400,350),'♫',font=font(104),fill='#ead8c4',anchor='mm')
    d.text((400,618),timing['title'],font=font(50),fill='#ead8c4',anchor='mm')
    cover.save(public/'take-release.jpg',quality=95)
    bg=Image.new('RGB',(1080,1920),'#111a2a')
    bg.save(public/'secret-room.jpg',quality=96)
    rig=dict(width=240,height=400,axisX=.45,frontY=.6,rearY=.53,touchY=.6,frontTip=[209,252],rearTip=[209,224])
    rig_path=work/'revision/calibrated-rigs.json'
    rig_path.write_text(json.dumps([rig]*10),encoding='utf-8')
    if assets:
        for relative in ('public','revision'):
            source = assets/relative
            if source.is_dir():
                shutil.copytree(source,work/relative,dirs_exist_ok=True)
        cover=Image.open(public/'take-release.jpg').convert('RGB')
    hud=Image.new('RGBA',(1080,2290))
    d=ImageDraw.Draw(hud)
    center(d,timing['title'],105,76,'#ffe5cc')
    center(d,'十位大师钢琴接力',213,34,'#dbc3b0')
    for i,s in enumerate(timing['sections'],1):
        y=380+i*148
        hud.alpha_composite(Image.open(public/f"avatar-{s['sprite']}.png").convert('RGBA').resize((104,104)),(75,y))
        d.text((203,y+9),s['name'],font=font(43),fill='#fff1df')
        d.text((205,y+70),s['touch'],font=font(23),fill='#e2ccbe')
        d.text((946,y+18),f'{i:02d} / 10',font=font(24),fill=s['color'])
    center(d,'十位大师钢琴接力',2045,41,'#ffe5cc')
    hud.save(work/'render/HUD-atlas.png')
    out=Image.new('RGB',(1080,1440),'#181d32')
    out.paste(cover.resize((608,608)),(236,70))
    d=ImageDraw.Draw(out)
    center(d,timing['title'],725,72,'#ffe5cc')
    center(d,'十位大师钢琴接力',832,35,'#dbc3b0')
    for i,s in enumerate(timing['sections']):
        x,y=82+(i%5)*190,952+(i//5)*197
        a=Image.open(public/f"avatar-{s['sprite']}.png").convert('RGBA').resize((137,137))
        out.paste(a,(x,y),a)
        d.text((x+68,y+152),s['name'],font=font(25),fill='#ffe5cc',anchor='mt')
    out.save(work/'cover.jpg',quality=96)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('midi',nargs='?',type=Path)
    p.add_argument('--work',type=Path,default=Path('work'))
    p.add_argument('--title',default='夜色练习曲')
    p.add_argument('--opening',default='钢琴片头')
    p.add_argument('--piano-label',default='YDP Grand Piano')
    p.add_argument('--watermark',default='春风吹')
    p.add_argument('--starts',help='十个交棒时刻，单位为去掉视频片头留白后的 MIDI 秒数')
    p.add_argument('--hits',help='两个贝多芬重击时刻，单位同 --starts')
    p.add_argument('--assets',type=Path)
    p.add_argument('--lyrics',type=Path)
    p.add_argument('--recording',action='store_true')
    p.add_argument('--font',default='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    p.add_argument('--font-index',default=2,type=int)
    args=p.parse_args()
    for folder in ('public','revision','render'):
        (args.work/folder).mkdir(parents=True,exist_ok=True)
    if not args.midi:
        args.midi=args.work/'demo.mid'
        demo_midi(args.midi)
    timing=make_timing(*read_midi(args.midi),args)
    artwork(args.work,timing,args.font,args.font_index,args.assets)
    lyrics=json.loads(args.lyrics.read_text()) if args.lyrics else []
    for line in lyrics:
        if not 0<=line['start']<line['end']<=timing['duration']:
            p.error('字幕时间必须落在视频时间线内。')
        line.setdefault('last',False)
        line.setdefault('english','')
        line.setdefault('chinese','')
    lyrics.sort(key=lambda row:row['start'])
    (args.work/'revision/lyrics-aligned.json').write_text(json.dumps(lyrics,ensure_ascii=False),encoding='utf-8')
    (args.work/'public/timing.json').write_text(json.dumps(timing,ensure_ascii=False),encoding='utf-8')
    for file in ('transition-motion.json','shaft-motion.json'):
        shutil.copyfile(HERE/file,args.work/'render'/file)
    save_midi(args.work/'performance.mid',timing)
    print('交棒（视频秒）', [round(x,3) for x in timing['switches']])
    print('重击（视频秒）', [round(x,3) for x in timing['hits']])
    print('总时长（秒）',timing['duration'])
