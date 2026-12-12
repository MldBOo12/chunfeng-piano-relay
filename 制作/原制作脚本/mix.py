"""Match the original phrase to the live piano entrance and write a lossless mix."""
from pathlib import Path
import json,subprocess,sys
import numpy as np
from prepare import TASKS, BASE

RATE=48000

def decode(path,seconds=None):
    args=['ffmpeg','-nostdin','-v','error','-i',str(path)]
    if seconds is not None:args+=['-t',str(seconds)]
    return np.frombuffer(subprocess.check_output(args+['-ar',str(RATE),'-ac','2','-f','f32le','-']),dtype='<f4').reshape(-1,2)

def rms(x):
    v=(np.abs(x)**2).mean(axis=1)
    if not len(v): return .001
    return max(.001,float(np.sqrt(v.mean())))

tag=sys.argv[1]
spec=TASKS[tag]
p=BASE/tag/'制作'
d=json.loads((p/'public/timing.json').read_text())
s=d['switches'][0]
trim=d['trim']
pre=d['sourceCut']
tail=d['sourceTail']
start=round(d['intro']*RATE)
release=round(s*RATE)
wave=np.array(decode(p/'render/piano.flac'),copy=True)
src=decode(BASE/'refs'/tag/spec['origin'],pre+tail+.08)
src=src[round(trim*RATE):round((pre+tail)*RATE)]
first=wave[release:release+round(1.43*RATE)]
reference=src[max(0,len(src)-round((tail+1.43)*RATE)):len(src)-round(tail*RATE)]
adjustment=np.clip((rms(first)/rms(reference))**.78,.34,1.18)
out=src.copy()*adjustment
if tag=='1216019':
    # Bring the brighter recorded melody down over the outgoing phrase.
    # The new piano transient remains audible over the decaying arrangement.
    settle=min(len(out),round(1.7*RATE))
    out[-settle:]*=np.linspace(1.,.71,settle,dtype='float32')[:,None]
    floor=min(len(wave)-release,round(1.76*RATE))
    wave[release:release+floor]*=np.linspace(1.18,1.,floor,dtype='float32')[:,None]
fade_len=round((tail+(.13 if tag=='974953' else .22))*RATE)
out[:220]*=np.linspace(0,1,220,dtype='float32')[:,None]**.75
out[-fade_len:]*=(np.maximum(0.,np.cos(np.linspace(0,np.pi*.5,fade_len)))**1.4)[:,None]
# Preserve the piano transient as the outgoing arrangement fades beneath it.
wave[start:start+len(out)]+=out
assert np.isfinite(wave).all(), "Non-finite audio in the mix"
peak=float(np.abs(wave).max())
if peak>.935:wave*=.935/peak
end=p/'render/mix.flac'
subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','f32le','-ar',str(RATE),'-ac','2','-i','-','-c:a','flac','-sample_fmt','s32','-bits_per_raw_sample','24',str(end)],input=wave.tobytes(),check=True)
for t in [d['intro'],s-.2,s,s+.2,*d['hits']]:
    k=round(t*RATE)
    print('cue',round(t,3),'rms',round(rms(wave[k:k+int(.125*RATE)]),4),flush=True)
print('Original gain',round(float(adjustment),3),'mix peak',round(peak,4),'frames',len(wave),flush=True)
