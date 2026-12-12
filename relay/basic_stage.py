"""Draw an independent 2D stage for testing the public project."""
from bisect import bisect_right
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

data=json.loads(Path(sys.argv[1]).read_text())
notes=data['notes']
times=[n[0] for n in notes]
public=Path(sys.argv[1]).parent
background=Image.open(public/'secret-room.jpg').convert('RGB').resize((1080,1920))
colors=[data['opening']['color'],*[s['color'] for s in data['sections']]]
lo=min(36,min(n[2] for n in notes))
hi=max(88,max(n[2] for n in notes))
keybed=1550
column=1080/(hi-lo+1)
lead=1.65
for i in range(round(60*data['duration'])):
    t=i/60
    im=background.copy()
    d=ImageDraw.Draw(im)
    upcoming=bisect_right(times,t+lead)
    active={}
    for on,off,pitch,velocity,hand,bar,chapter,_ in notes[:upcoming]:
        if off<t:
            continue
        x=(pitch-lo+.5)*column
        low=min(keybed,keybed-(on-t)*700)
        high=max(610,keybed-(off-t)*700)
        if low>high:
            d.rounded_rectangle((x-4,high,x+4,low),radius=4,fill=colors[chapter+1])
        if on<=t<off:
            active[pitch]=colors[chapter+1]
    for pitch in range(lo,hi+1):
        x=(pitch-lo)*column
        color=active.get(pitch,'#e9e2d8' if pitch%12 in (0,2,4,5,7,9,11) else '#282837')
        d.rectangle((x,keybed,x+column-1,keybed+138),fill=color)
    sys.stdout.buffer.write(im.tobytes())
