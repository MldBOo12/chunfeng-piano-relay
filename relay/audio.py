"""Render the approved YDP at the exact picture times using FluidSynth."""
import argparse
import ctypes as c
import json
from pathlib import Path
import subprocess

import numpy as np

ROOT=Path(__file__).resolve().parent
RATE=48000
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--timing',type=Path,required=True)
parser.add_argument('--soundfont',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
options=parser.parse_args()

api=c.CDLL('libfluidsynth.so.3')
ptr, number, integer, string=c.c_void_p,c.c_double,c.c_int,c.c_char_p


def bind(name, result, *args):
    function=getattr(api, name)
    function.restype=result
    function.argtypes=list(args)
    return function


settings=bind('new_fluid_settings',ptr)()
assert settings
bind('fluid_settings_setnum',integer,ptr,string,number)(settings,b'synth.sample-rate',RATE)
bind('fluid_settings_setnum',integer,ptr,string,number)(settings,b'synth.gain',.32)
bind('fluid_settings_setint',integer,ptr,string,integer)(settings,b'synth.chorus.active',0)
synth=bind('new_fluid_synth',ptr,ptr)(settings)
assert synth
try:
    sf=bind('fluid_synth_sfload',integer,ptr,string,integer)(synth,bytes(options.soundfont),0)
    assert sf>=0
    assert bind('fluid_synth_program_select',integer,ptr,integer,integer,integer,integer)(synth,0,sf,0,0)==0
    for name,value in (('roomsize',.33),('damp',.44),('width',.66),('level',.17)):
        bind('fluid_synth_set_reverb_group_'+name,integer,ptr,integer,number)(synth,-1,value)
    on=bind('fluid_synth_noteon',integer,ptr,integer,integer,integer)
    off=bind('fluid_synth_noteoff',integer,ptr,integer,integer)
    cc=bind('fluid_synth_cc',integer,ptr,integer,integer,integer)
    write=bind('fluid_synth_write_float',integer,ptr,integer,ptr,integer,integer,ptr,integer,integer)
    data=json.loads(options.timing.read_text())
    count=round(data['duration']*RATE)
    wave=np.zeros((count,2), dtype=np.float32)
    queue=[]
    for at,end,pitch,velocity,hand,bar,chapter,visual_end in data['notes']:
        if chapter < 0 and data.get('has_recording',False):
            continue
        queue.append((round(at*RATE),2,pitch,velocity))
        queue.append((round(end*RATE),0,pitch,0))
    queue += [(round(t*RATE),1,64,v) for t,v in data['pedal']]
    queue=[item for item in queue if 0<=item[0]<=count]
    queue.append((count,3,0,0))
    pos=0
    for until,kind,key,value in sorted(queue):
        if until>pos:
            addr=wave.ctypes.data+pos*8
            assert write(synth,until-pos,addr,0,2,addr,1,2)==0
            pos=until
        if kind==0:
            off(synth,0,key)
        elif kind==1:
            cc(synth,0,key,value)
        elif kind==2:
            on(synth,0,key,value)
    peak=np.max(np.abs(wave))
    wave *= min(2.8,.84/max(float(peak),1e-9))
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(RATE),'-ac','2','-i','-',
                   '-c:a','flac','-sample_fmt','s32','-bits_per_raw_sample','24',str(options.output)],
                   input=wave.tobytes(),check=True)
    print('YDP lossless render',count/RATE,'seconds, pre-normalization peak',peak)
finally:
    bind('delete_fluid_synth',None,ptr)(synth)
    bind('delete_fluid_settings',None,ptr)(settings)
