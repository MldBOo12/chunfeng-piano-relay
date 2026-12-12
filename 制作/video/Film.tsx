import React,{useMemo} from 'react';
import {AbsoluteFill,Composition,Easing,Img,interpolate,registerRoot,staticFile,useCurrentFrame,useVideoConfig} from 'remotion';
import {Keyboard} from './Keyboard';
import {Chapter,Rig,Timing,VideoProps,clamp,smooth,upperBound} from './types';
import timing from '../public/timing.json';
import rigs from '../public/rigs.json';
import cameras from '../public/camera.json';
import keyframes from '../public/keyframes.json';

const serif='Georgia, "Noto Serif CJK SC", serif';
const sans='"Noto Sans CJK SC", sans-serif';
const cream='#f7ecd9';
const secondary='#c6cfdf';
const tint='#d7b995';
const stage=staticFile('secret-room.jpg');
const raw=timing as Timing;
const data={timing:raw,rigs,cameras,keyframes} as VideoProps;

const Avatar:React.FC<{i:number;size:number;border:string;opacity?:number}>=({i,size,border,opacity=1})=>
  <div style={{width:size,height:size,borderRadius:'50%',background:'#172538',border:'2px solid '+border,padding:2,opacity,boxSizing:'border-box',flexShrink:0}}>
    <Img src={staticFile(`avatar-${i}.png`)} style={{width:'100%',height:'100%',borderRadius:'50%'}}/>
  </div>;

const Title:React.FC<{amount:number}>=({amount})=><div style={{position:'absolute',top:88,left:59,right:59,textAlign:'center'}}>
  <div style={{fontFamily:sans,fontSize:25,color:tint,letterSpacing:3}}>{raw.opening.school}</div>
  <div style={{fontFamily:serif,fontSize:75,fontWeight:500,color:cream,lineHeight:1.22,marginTop:21,letterSpacing:-1.1}}>
    {raw.title}
  </div>
  <div style={{fontFamily:sans,fontSize:34,marginTop:15,color:'#e6d0b5'}}>十位大师钢琴接力</div>
  <div style={{position:'absolute',top:224,left:0,right:0,color:cream,fontSize:41,opacity:amount}}>十位大师钢琴接力</div>
</div>;

function tintLayer(color:string,dimmer:number){
  return `radial-gradient(ellipse at 14% 42%, ${color}${dimmer?'21':'16'}, transparent 56%), radial-gradient(ellipse at 94% 73%, ${color}20, transparent 48%)`;
}

const PlayerCard:React.FC<{c:Chapter;n:number;opacity:number;lift:number}>=({c,n,opacity,lift})=>
  <div style={{position:'absolute',left:75,right:76,top:438,opacity,transform:`translateY(${lift}px)`,display:'flex',alignItems:'center',gap:22}}>
    {c.sprite<0?
      <div style={{width:100,height:100,border:'2px solid #9dabc7',borderRadius:'50%',display:'grid',placeItems:'center',color:cream,fontSize:41,background:'#19263b'}}>原</div>:
      <Avatar i={c.sprite} size={104} border={c.color}/>}
    <div style={{display:'flex',flexDirection:'column',gap:4}}>
      <div style={{fontWeight:700,fontSize:n<0?40:49,color:cream,lineHeight:1.06}}>{c.name}</div>
      <div style={{fontSize:23,color:tint}}>{c.school}　{c.example}</div>
      <div style={{fontSize:24,color:secondary}}>{c.touch}</div>
    </div>
    <div style={{position:'absolute',right:0,top:6,fontFamily:serif,fontSize:28,color:c.color}}>
      {n<0?'原曲主题':`${String(n+1).padStart(2,'0')} / 10`}
    </div>
  </div>;

const Progress:React.FC<{t:number;timing:Timing;index:number}>=({t,timing,index})=>{
  const total=timing.scoreEnd-timing.intro;
  const frac=clamp((t-timing.intro)/total);
  const a=index>=0?timing.switches[index]:timing.intro;
  const b=timing.switches[index+1]??timing.scoreEnd;
  const chapter=index>=0?timing.sections[index]:timing.opening;
  const current=clamp((t-a)/(b-a));
  return <div style={{position:'absolute',left:77,right:78,top:577,height:24}}>
    <div style={{position:'absolute',height:2,top:2,left:0,right:0,background:'#7982946e'}}/>
    <div style={{position:'absolute',height:3,top:1,left:0,width:`${frac*100}%`,background:'#e6c99f'}}/>
    {timing.switches.map((x,i)=><div key={i} style={{position:'absolute',width:5,height:5,top:0,borderRadius:'50%',left:`${(x-timing.intro)/total*100}%`,background:i<=index?'#fae0b9':'#7f8ba6'}}/>)}
    <div style={{position:'absolute',height:2,top:11,left:0,width:`${current*100}%`,background:chapter.color,opacity:.53}}/>
  </div>;
};

const Puppet:React.FC<{c:Chapter;rig:Rig;t:number;timing:Timing;stamps:number[];opacity:number;end:number}>=({c,rig,t,timing,stamps,opacity,end})=>{
  if(c.sprite<0||opacity<=.001)return null;
  const right=c.name==='贝多芬';
  const index=upperBound(stamps,t);
  let front=0,rear=0;
  for(let j=Math.max(0,index-23);j<index;j++){
    const [on,,pitch,vel,hand]=timing.notes[j];
    const dt=t-on;
    if(dt>.21)continue;
    const impact=Math.sin(Math.PI*clamp(dt/.128))*Math.exp(-3.9*dt)*(vel/90);
    if(hand===0)front=Math.max(front,impact);
    else rear=Math.max(rear,impact);
  }
  let accent=0,lift=0;
  if(right)for(const moment of timing.hits){
    const d=t-moment;
    if(d>=-.46&&d<0)lift=Math.max(lift,smooth((d+.46)/.38));
    if(d>=0&&d<.30)accent=Math.max(accent,Math.exp(-d*16)*(1-smooth(d/.32)));
  }
  const height=350;
  const width=height*rig.width/rig.height;
  const baseX=76+18*(1-opacity);
  const baseY=668+(1-opacity)*8;
  const frontAngle=-32*lift+14*accent+5.2*front;
  const backAngle=-16*lift+9*accent+4.3*rear;
  const layer:React.CSSProperties={position:'absolute',left:0,top:0,width,height,objectFit:'fill'};
  return <div style={{position:'absolute',inset:0,opacity:opacity*(1-end),pointerEvents:'none'}}>
    <div style={{position:'absolute',left:baseX,top:baseY,width,height}}>
      <Img src={staticFile(`cast-${c.sprite}-rear.png`)} style={{...layer,transformOrigin:`${rig.axisX*100}% ${rig.rearY*100}%`,transform:`rotate(${backAngle}deg)`}}/>
      <Img src={staticFile(`cast-${c.sprite}-body.png`)} style={layer}/>
      <Img src={staticFile(`cast-${c.sprite}-front.png`)} style={{...layer,transformOrigin:`${rig.axisX*100}% ${rig.frontY*100}%`,transform:`rotate(${frontAngle}deg)`}}/>
    </div>
  </div>;
};

function format(s:number){
  const t=Math.max(0,Math.floor(s));
  return `${Math.floor(t/60)}:${String(t%60).padStart(2,'0')}`;
}

const Film:React.FC<VideoProps> = ({timing,rigs,keyframes,cameras})=>{
  const f=useCurrentFrame();
  const {fps}=useVideoConfig();
  const t=f/fps;
  const stamps=useMemo(()=>timing.notes.map(n=>n[0]),[timing]);
  const idx=upperBound(timing.switches,t)-1;
  const sequence=[timing.opening,...timing.sections];
  let outgoing=idx+1,incoming=idx+1,cross=1;
  for(const i of [idx,idx+1]) {
    if(i<0||i>=timing.switches.length)continue;
    const at=timing.switches[i];
    if(t>=at-.45&&t<at+.48){
      outgoing=i;incoming=i+1;
      cross=smooth((t-at+.45)/.93);
      break;
    }
  }
  const outro=smooth((t-timing.scoreEnd+3.0)/4.1);
  const header=1-smooth((t-6.3)/2.25);
  const accents=timing.hits.map(h=>t>=h&&t-h<.6? (1-smooth((t-h)/.6))*Math.exp(-(t-h)*5):0);
  const hit=Math.max(0,...accents);
  const display=t<timing.intro?1:Math.min(timing.markers.length,upperBound(timing.markers,t));
  const progressColor=sequence[incoming].color;
  // Phase the name and figure hand-off so two performers never read on top
  // of each other. The upper instrument is a single shared prop.
  const oldFigure = outgoing===incoming?0:1-smooth(cross/.53);
  const newFigure = outgoing===incoming?1:smooth((cross-.42)/.50);
  const oldName = outgoing===incoming?0:1-smooth(cross/.46);
  const newName = outgoing===incoming?1:smooth((cross-.47)/.51);
  const oldRig=rigs[sequence[outgoing].sprite];
  const newRig=rigs[sequence[incoming].sprite];
  const p1=oldRig??newRig,p2=newRig??oldRig;
  const pianoX=(r:Rig)=>76+350*r.width/r.height*.91-223*.24;
  const pianoY=(r:Rig)=>668+350*r.touchY+3-246*.504;
  const pianoAlpha=1-smooth(outro)*.87;

  return <AbsoluteFill style={{backgroundColor:'#111927',color:cream,fontFamily:sans}}>
    <Img src={stage} style={{position:'absolute',width:'100%',height:'100%',objectFit:'cover'}}/>
    <AbsoluteFill style={{background:'linear-gradient(180deg,#0c1625a6 0%,#111a2e33 45%,#0d16273d 68%,#0b131bcc 100%)'}}/>
    <AbsoluteFill style={{background:tintLayer(sequence[outgoing].color,1),opacity:1-cross}}/>
    <AbsoluteFill style={{background:tintLayer(sequence[incoming].color,0),opacity:cross}}/>
    {hit>.007&&<AbsoluteFill style={{opacity:hit*.45,background:'radial-gradient(ellipse at 50% 82%,#ed916562 1%,transparent 39%)'}}/>}
    <Title amount={header}/>
    <div style={{position:'absolute',left:161,right:161,top:354,display:'flex',gap:20,justifyContent:'center',opacity:1-smooth((t-8.0)/1.85)}}>
      {timing.sections.map((c,i)=>{
        const p=smooth((t-timing.intro+.22-i*.465)/.41);
        return <div key={c.sprite} style={{opacity:p,transform:`translateY(${13*(1-p)}px)`}}><Avatar i={c.sprite} size={57} border={c.color}/></div>;
      })}
    </div>
    {outgoing!==incoming&&<PlayerCard c={sequence[outgoing]} n={outgoing-1} opacity={oldName} lift={-10*cross}/>}
    <PlayerCard c={sequence[incoming]} n={incoming-1} opacity={newName} lift={12*(1-cross)}/>
    <Progress timing={timing} t={t} index={idx}/>
    {p1&&p2&&<Img src={staticFile('upper-piano.png')} style={{position:'absolute',left:pianoX(p1)+(pianoX(p2)-pianoX(p1))*cross,top:pianoY(p1)+(pianoY(p2)-pianoY(p1))*cross,width:223,height:246,opacity:pianoAlpha*(oldRig?.89:.89*newFigure),filter:'brightness(.85)'}}/>}
    {outgoing!==incoming&&sequence[outgoing].sprite>=0&&
      <Puppet c={sequence[outgoing]} rig={rigs[sequence[outgoing].sprite]} opacity={oldFigure} t={t} timing={timing} stamps={stamps} end={outro*.85}/>}
    {sequence[incoming].sprite>=0&&<Puppet c={sequence[incoming]} rig={rigs[sequence[incoming].sprite]} opacity={newFigure} t={t} timing={timing} stamps={stamps} end={outro*.85}/>}
    <Keyboard timing={timing} cameras={cameras} keyframes={keyframes}/>
    <div style={{position:'absolute',left:74,right:75,bottom:133,color:secondary}}>
      <div style={{display:'flex',justifyContent:'space-between',fontFamily:serif,fontSize:21,borderBottom:'1px solid #a9937659',paddingBottom:12,color:'#d8c09f',letterSpacing:1.1}}>
        <span>YDP Grand Piano</span><span>{format(Math.min(t,timing.scoreEnd)-timing.intro)} / {format(timing.scoreEnd-timing.intro)}</span>
      </div>
      <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',paddingTop:12,fontSize:23}}><span style={{color:progressColor}}>●</span><span>第 {String(display).padStart(3,'0')} / {timing.markers.length} 小节</span></div>
    </div>
    <div style={{position:'absolute',left:92,right:92,top:694,border:'1px solid #b39375a1',borderRadius:20,background:'#0f1a2be5',opacity:outro,transform:`translateY(${(1-outro)*17}px)`,textAlign:'center',padding:'37px 18px'}}>
      <div style={{fontSize:48,fontWeight:700}}>你喜欢哪位大师？</div>
      <div style={{color:'#e6c9a2',fontSize:33,marginTop:16}}>点赞收藏加关注，下期投稿就是你！</div>
      <div style={{color:secondary,fontSize:20,marginTop:21}}>YDP Grand Piano · Roberto / FreePats · CC BY 3.0</div>
    </div>
  </AbsoluteFill>;
};

const Cover:React.FC<VideoProps> = ({timing})=>
  <AbsoluteFill style={{background:'#faf6e5',color:'#253c3c',fontFamily:sans}}>
    <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 27%, #fcf9ea, #f7f0dd 70%, #eee5d1 100%)'}}/>
    <Img src={staticFile('take-release.jpg')} style={{position:'absolute',left:60,top:77,width:960,height:960,mixBlendMode:'multiply'}}/>
    <div style={{position:'absolute',left:104,right:104,top:1075,borderTop:'1px solid #76887d70',textAlign:'center',paddingTop:37}}>
      <div style={{fontFamily:serif,fontSize:26,letterSpacing:5,color:'#596d65'}}>TEN MASTERS AT THE PIANO</div>
      <div style={{fontFamily:serif,fontSize:53,letterSpacing:6,marginTop:10,color:'#2c4945'}}>{raw.title} · 十位大师钢琴接力</div>
    </div>
    <div style={{position:'absolute',left:75,right:75,top:1295,display:'grid',gridTemplateColumns:'repeat(5,1fr)',rowGap:45}}>
      {timing.sections.map((s)=><div key={s.sprite} style={{display:'flex',flexDirection:'column',alignItems:'center',gap:13}}>
        <Avatar i={s.sprite} size={126} border="#708d80"/>
        <div style={{fontSize:s.name.length>5?23:28,fontWeight:650,color:'#2d4441',textAlign:'center',whiteSpace:'nowrap'}}>{s.name}</div>
      </div>)}
    </div>
    <div style={{position:'absolute',bottom:112,left:104,right:104,borderTop:'1px solid #76887d70'}}/>
  </AbsoluteFill>;

const DouyinCover:React.FC<VideoProps> = ({timing})=>
  <AbsoluteFill style={{background:'#181d37',fontFamily:sans,color:'#fcf0df'}}>
    <Img src={stage} style={{position:'absolute',inset:0,width:'100%',height:'100%',objectFit:'cover',objectPosition:'center 57%',opacity:.88}}/>
    <AbsoluteFill style={{background:'linear-gradient(0deg,#181d37f5 0%,#222643d9 42%,#36335222 100%)'}}/>
    <div style={{position:'absolute',left:224,top:54,width:632,height:632,boxSizing:'border-box',borderRadius:19,overflow:'hidden',border:'2px solid #f4d6bd80',boxShadow:'0 10px 52px #0c152f99'}}>
      <Img src={staticFile('take-release.jpg')} style={{width:'100%',height:'100%',objectFit:'contain'}}/>
    </div>
    <div style={{position:'absolute',top:725,left:62,right:62,textAlign:'center'}}>
      <div style={{fontFamily:serif,fontSize:95,lineHeight:1.03,letterSpacing:-2}}>{raw.title}</div>
      <div style={{fontSize:34,marginTop:22,color:'#f4d1b4',letterSpacing:5}}>十位大师钢琴接力</div>
    </div>
    <div style={{position:'absolute',left:65,right:65,top:952,display:'grid',gridTemplateColumns:'repeat(5,1fr)',rowGap:31}}>
      {timing.sections.map((artist)=><div key={artist.sprite} style={{display:'flex',flexDirection:'column',alignItems:'center',gap:9}}>
        <Avatar i={artist.sprite} size={141} border="#c7b6c9"/>
        <div style={{fontSize:artist.name.length>5?25:30,fontWeight:700,lineHeight:'39px',whiteSpace:'nowrap'}}>{artist.name}</div>
      </div>)}
    </div>
  </AbsoluteFill>;

const HUDAtlas:React.FC<VideoProps> = ({timing})=><AbsoluteFill style={{fontFamily:sans,color:cream}}>
   <Title amount={0}/>
   <div style={{position:'absolute',left:0,right:0,top:300,textAlign:'center',color:cream,fontSize:41}}>十位大师钢琴接力</div>
   {[timing.opening,...timing.sections].map((c,i)=><div key={i} style={{position:'absolute',left:0,right:0,top:380+i*148-438}}>
     <PlayerCard c={c} n={i-1} opacity={1} lift={0}/>
   </div>)}
   <div style={{position:'absolute',left:92,right:92,top:2030,border:'1px solid #b39375a1',borderRadius:20,background:'#0f1a2be5',textAlign:'center',padding:'37px 18px'}}>
     <div style={{fontSize:48,fontWeight:700}}>你喜欢哪位大师？</div>
     <div style={{color:'#e6c9a2',fontSize:33,marginTop:16}}>点赞收藏加关注，下期投稿就是你！</div>
     <div style={{color:secondary,fontSize:20,marginTop:21}}>YDP Grand Piano · Roberto / FreePats · CC BY 3.0</div>
   </div>
</AbsoluteFill>;
const Root:React.FC=()=> <>
  <Composition id="SacredFilm" component={Film} width={1080} height={1920} fps={60} durationInFrames={Math.ceil(raw.duration*60)} defaultProps={data}/>
  <Composition id="SacredHUD" component={HUDAtlas} width={1080} height={2290} fps={60} durationInFrames={1} defaultProps={data}/>
  <Composition id="SacredCover" component={Cover} width={1080} height={1920} fps={60} durationInFrames={1} defaultProps={data}/>
  <Composition id="ZangHuaDouyinCover" component={DouyinCover} width={1080} height={1440} fps={60} durationInFrames={1} defaultProps={data}/>
</>;
registerRoot(Root);
