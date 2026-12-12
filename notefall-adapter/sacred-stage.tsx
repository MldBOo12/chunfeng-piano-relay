import React from 'react'
import { createRoot } from 'react-dom/client'
import { Scene } from './scene/Scene'
import { useStore, defaultSettings, type Settings } from './store'
import { NOTE_LOOK_PRESETS } from './notes/looks/noteLook'
import { audioEngine } from './audio/engine'
import { setActiveClock, VirtualClock } from './audio/clock'
import { getR3FState, setExportFps } from './scene/exportBridge'
import { enterSceneExportMode } from './export/sceneExportMode'
import { useStageBackground } from './scene/stageBackground'
import { renderSongVideo } from './export/renderVideo'
import type { ParsedSong } from './midi/types'

type Source = typeof import('../public/relay-timing.json')
const src = await fetch('/relay-timing.json').then(r=>r.json()) as Source

// This file only sets a Notefall visual preset and connects the verified piano
// timeline. Upstream owns key geometry, projection, Glow, pan, and export.
const librarySettings: Partial<Settings> = {
  ...NOTE_LOOK_PRESETS.plain,
  videoAspect:'9:16', cameraPos:[0,-7.8,12.8],cameraLookAt:[0,2.6,0],cameraFov:38,
  // One steady 88-key window covers this performance, including Liszt’s upper octave.
  keyboardScreenY:.15,cameraFollowEnabled:true,cameraFollowMinKeys:53,cameraFollowMargin:0,
  cameraFollowSmooth:1.8,cameraFollowNoteStretch:.74,
  backgroundColor:'#101626',backgroundImageOpacity:.80,
  whiteKeyColor:'#e6e2d9',blackKeyColor:'#28202d',keyboardBrightness:.73,whiteKeyFrontShade:.84,
  noteColorMode:'solid',noteOpacity:.89,noteEmissive:1.06,noteWidthScale:.64,noteMinLength:.026,
  noteCornerRadius:.19,note2dGloss:0,note2dShimmer:0,note2dFillElevation:50,
  bloomEnabled:true,bloomIntensity:.53,bloomThreshold:.42,bloomSmoothing:.54,bloomRadius:.67,
  flashEnabled:true,flashFollowNote:true,flashIntensity:1.12,flashWhiten:.49,flashCoreSize:.37,flashCoreSoftness:.77,
  flashRays:.08,flashFlicker:0,flashHaze:.16,flashHazeWidth:2.7,flashHazeHeight:.75,
  noteRaysEnabled:false,particlesEnabled:true,particleDotCount:1.15,particleFogEnabled:false,particleStarsEnabled:false,
  particleRaysEnabled:false,particleDotBrightness:1.4,particleDotOpacity:.48,particleLife:.48,
  hitLightEnabled:true,hitLight:1.03,hitLightFollowNote:true,hitLightWhiten:.32,hitLightWidth:1.14,hitLightReach:1.3,
  keyGlowEnabled:true,keyGlowFollowNote:true,keyGlowIntensity:1.18,keyGlowDecay:.12,
  hitLineEnabled:false,octaveLinesEnabled:true,handsEnabled:false,handVideoEnabled:false,noteLabelsEnabled:false,
  previewHighFps:true, volume:0
}

function configure(start=0, stop=src.duration, patch:Partial<Settings>={}, keepTail=false){
  const chapters=[src.opening,...src.sections]
  const trackColors:Record<string,string>={}
  const tracks=chapters.flatMap((c,i)=>{
    trackColors[String(i*2)]=c.color
    trackColors[String(i*2+1)]=c.left
    return [{name:c.name+' · 右手',hasNotes:true},{name:c.name+' · 左手',hasNotes:true}]
  })
  const song:ParsedSong={
    name:src.title,
    duration:stop-start-(keepTail?3:0),
    notes:src.notes.flatMap((n,id)=>{
      const [on,off,midi,v,h,bar,chapter]=n
      if(on>=stop || off<=start)return []
      return [{id,midi,time:Math.max(0,on-start),duration:Math.min(stop,off)-Math.max(start,on),velocity:v/127,track:(chapter+1)*2+h,hand:h?'L':'R'}]
    }),
    pedals:src.pedal.filter(([t])=>t>=start && t<stop).map(([time,v])=>({time:time-start,value:v/127})),
    tracks,
  }
  const hitTime=src.hits.filter(t=>t>=start&&t<stop).map(t=>t-start)
  const peaks=hitTime.flatMap(t=>[
    {time:Math.max(0,t-.18),settings:{flashIntensity:1.12,flashHaze:.16, keyGlowIntensity:1.18}},
    {time:t,settings:{flashIntensity:1.51,flashHaze:.42,keyGlowIntensity:1.34}},
    {time:t+.53,settings:{flashIntensity:1.12,flashHaze:.16,keyGlowIntensity:1.18}},
  ])
  const ranked=[{time:0,settings:{flashIntensity:1.12,flashHaze:.16,keyGlowIntensity:1.18}},...peaks]
  const settings={...defaultSettings,...librarySettings,...patch,trackColors,settingsKeyframes:ranked}
  useStore.getState().setSong(song)
  useStore.setState({settings})
  audioEngine.loadSong(song)
  audioEngine.setVolume(0)
  return {song, settings}
}
configure()
createRoot(document.getElementById('root')!).render(<Scene />)
let active=false;
async function ready() {
  for(let i=0;i<180;i++){
    if(getR3FState())return
    await new Promise(r=>setTimeout(r,50))
  }
  throw Error('Notefall visualizer did not mount')
}
async function stage(){
  if(active)return
  const art=await fetch('/relay-room.jpg').then(r=>r.arrayBuffer())
  await useStageBackground.getState().setFromBytes(art,'image/jpeg','relay-room.jpg')
  active=true
}
const app={
 async benchmark(w:number,h:number,patch:Partial<Settings>={}){
  await ready();await stage()
  configure(193.15,197.25,patch)
  await new Promise(r=>setTimeout(r,120))
  const r3f=getR3FState()!
  const restore=enterSceneExportMode(r3f,w,h)
  const clock=new VirtualClock()
  setActiveClock(clock)
  setExportFps(60)
  audioEngine.beginExportPlayback()
  const context=r3f.gl.getContext()
  const ext=context.getExtension('WEBGL_debug_renderer_info')
  const glName=ext?context.getParameter(ext.UNMASKED_RENDERER_WEBGL):''
  try{
    const start=performance.now()
    for(let n=0;n<70;n++){
      clock.setTime(n/60)
      r3f.advance(n/60,true)
      const shot=new VideoFrame(r3f.gl.domElement,{timestamp:Math.round(n*1e6/60)})
      shot.close()
      if(n%14===13)console.log('notefall frame',n,((performance.now()-start)/1000).toFixed(2),glName)
    }
    context.finish()
    return {seconds:(performance.now()-start)/1000,glName,supported:(await VideoEncoder.isConfigSupported({codec:'avc1.42002a',width:w,height:h,framerate:60,bitrate:9000000})).supported}
  } finally {audioEngine.endExportPlayback();restore()}
 },
 async snapshot(s:number,w=720,h=1280,patch:Partial<Settings>={}){
  await ready();await stage()
  const start=Math.max(0,s-1.9)
  configure(start,s+4.5,patch)
  await new Promise(r=>setTimeout(r,100))
  const r3f=getR3FState()!
  const restore=enterSceneExportMode(r3f,w,h)
  const clock=new VirtualClock()
  setActiveClock(clock)
  setExportFps(60)
  audioEngine.beginExportPlayback()
  const t=s-start
  try{
    for(let n=Math.max(0,Math.round(t*60)-14);n<=Math.round(t*60);n++){
      clock.setTime(n/60)
      r3f.advance(n/60,true)
    }
    return r3f.gl.domElement.toDataURL('image/jpeg',.94)
  }finally{audioEngine.endExportPlayback();restore()}
 },
 async export(from:number,to:number,w:number,h:number,patch:Partial<Settings>={},full=false){
  await ready();await stage()
  const {song,settings}=configure(from,to,patch,full)
  await new Promise(r=>setTimeout(r,125))
  const begun=performance.now()
  let prev=0
  const rendered=await renderSongVideo(song,settings,{
    codec:'h264',width:w,height:h,fps:60,videoBitrateKbps:w>=720?10200:8000,audio:null,
    onProgress:(v)=>{if(v.phase==='rendering'&&(v.progress-prev>.022||v.progress===1)){prev=v.progress;console.log('notefall progress',v.progress,(performance.now()-begun)/1000)}},
  })
  console.log('notefall export',rendered.size,'bytes',((performance.now()-begun)/1000).toFixed(2),'sec')
  return URL.createObjectURL(rendered)
 },
}
Object.assign(window,{sacredStage:app})
