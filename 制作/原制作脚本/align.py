"""Compare transcribed MIDI with actual releases and the reference score playback."""
from bisect import bisect_right
from pathlib import Path
import json, sys, subprocess
import numpy as np
from scipy.signal import resample_poly

BASE=Path(__file__).parent
RATE=16000
HOP=320
STEP=HOP/RATE
NFFT=4096

class Score:
    def __init__(self, path):
        self.raw = json.loads(path.read_text())
        self.bars = sorted((int(k),v['measure']+1,v['duration']) for k,v in self.raw['measures'].items())
        self.positions = [b[0] for b in self.bars]
        self.tempo = [(d['tick'],d['tempo']/480e6) for d in self.raw['tempos']]
        self.tempo_ticks = [t for t,_ in self.tempo]
        self.tempo_secs = [0.]
        for (a,r),(b,_) in zip(self.tempo,self.tempo[1:]):
            self.tempo_secs.append(self.tempo_secs[-1]+(b-a)*r)
        self.notes = []
        for e in self.raw['events']:
            msg = e['event']
            if msg[0]&240 != 144 or not msg[2] or not e.get('duration'):
                continue
            at,end=e['tick'],e['tick']+e['duration']
            i = bisect_right(self.positions,at)-1
            self.notes.append((at,end,msg[1],msg[2],e['track'],i))
        self.notes.sort()
    def secs(self,tick):
        i=bisect_right(self.tempo_ticks,tick)-1
        return self.tempo_secs[i]+(tick-self.tempo_ticks[i])*self.tempo[i][1]

def audio(path, stop=65):
    a=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-t',str(stop),'-ar',str(RATE),'-ac','1','-f','f32le','-'])
    return np.frombuffer(a,dtype='<f4')

def features(wave):
    padded=np.pad(wave,(NFFT//2,NFFT//2))
    window=np.hanning(NFFT)
    frames=np.lib.stride_tricks.sliding_window_view(padded,NFFT)[::HOP]
    fft=np.abs(np.fft.rfft(frames*window,axis=1)).astype('float32')
    freq=440*2**((np.arange(32,100)-69)/12)
    pitches=[]
    for hz in freq:
        i0=max(1,round(hz/(RATE/NFFT)*.986))
        i1=max(i0+1,round(hz/(RATE/NFFT)*1.014)+1)
        pitches.append(fft[:,i0:i1].max(axis=1))
    p=np.array(pitches).T
    bass=np.zeros((len(p),12),dtype='float32')
    treble=bass.copy()
    for i in range(p.shape[1]):
        channel=bass if i+32<59 else treble
        channel[:,(i+32)%12]+=p[:,i]**.68
    stacked=np.hstack([bass,treble])
    stacked-=np.mean(stacked,axis=1,keepdims=True)
    return stacked/np.maximum(.001,np.linalg.norm(stacked,axis=1,keepdims=True)),p

def model(score, start, stop, sample, origin):
    length=round((stop-origin)/sample)+1
    out=np.zeros((length,24),dtype='float32')
    for a,b,n,v,hand,_ in score.notes:
        s=score.secs(a)
        if s>=stop:break
        end=score.secs(b)
        if end<=start:continue
        l=max(0,round((s-origin)/sample))
        r=min(length,max(l+1,round((end-origin)/sample)))
        x=(n%12)+(12 if hand==0 else 0)
        i=np.arange(r-l) if r>l else []
        if len(i):out[l:r,x]+=v*.01*(.62+.38*np.exp(-i*sample/.18))
    out-=np.mean(out,axis=1,keepdims=True)
    w=np.linalg.norm(out,axis=1)
    out/=np.maximum(.001,w[:,None])
    return out,w

def match(score, clip, start, length, min_rate, max_rate):
    # Search globally for a rate and offset, allow a uniform pitch shift.
    rawstart=score.secs(score.bars[start][0])
    a,_=features(audio(clip))
    model_step=.05
    b,w=model(score,rawstart,rawstart+length,model_step,rawstart)
    mask=w>.1
    offsets=np.arange(0,min(len(a)*STEP-3,38),.06)
    rates=np.linspace(min_rate,max_rate,61)
    times=np.arange(len(b))[mask]*model_step
    wanted=b[mask]
    lo,high=wanted[:,:12],wanted[:,12:]
    alt=np.stack([np.hstack([np.roll(lo,j,axis=1),np.roll(high,j,axis=1)]) for j in range(-6,6)],axis=2)
    results=[]
    for rate in rates:
        index=np.rint((offsets[:,None]+times[None,:]*rate)/STEP).astype(int)
        selectable=np.max(index,axis=1)<len(a)
        if not selectable.any():continue
        sim=np.einsum('btc,tcp->bp',a[index[selectable]],alt,optimize=True)/len(times)
        k,j=np.unravel_index(sim.argmax(),sim.shape)
        results.append((float(sim[k,j]),float(rate),float(offsets[selectable][k]),int(j-6),start+1))
    return max(results)

if __name__=='__main__':
    ids=sys.argv[1:] or ['974953','1150561','1216019']
    for tag in ids:
        target=BASE/'refs'/tag
        s=Score(target/'midi.json')
        for path in sorted(list(target.glob('*.mp3'))+list(target.glob('*.m4a'))):
            if path.name not in ('score.mp3','alt-0.mp3','qq-program.m4a','kg-program.mp3'):
                continue
            choices=[]
            scale=(.47,.68) if tag=='974953' else (.60,1.19)
            if tag=='1150561' and path.name!='score.mp3':scale=(.44,1.15)
            scale=(.89,1.12) if path.name=='score.mp3' and tag!='974953' else scale
            for start in (0,1,4,8,12,20):
                m=match(s,path,start,12 if tag=='974953' else 14,*scale)
                choices.append(tuple(round(x,4) if isinstance(x,float) else x for x in m))
            print(tag,path.name,sorted(choices,reverse=True),flush=True)
