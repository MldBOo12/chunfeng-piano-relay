import React,{useLayoutEffect,useRef} from 'react';
import {staticFile,useCurrentFrame,useDelayRender} from 'remotion';
import {
  AmbientLight, AdditiveBlending, BoxGeometry, Color, DirectionalLight, DynamicDrawUsage, Group, InstancedMesh,
  Matrix4, Mesh, MeshBasicMaterial, MeshLambertMaterial, Object3D, PerspectiveCamera,
  PlaneGeometry, Quaternion, Scene, SRGBColorSpace, TextureLoader, Vector3, WebGLRenderer,
} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {blackPitches,isBlack,pitchPosition,whitePitches} from './keyboard-positions';
import {CameraTable,KeyFrameTable,Note,Timing,clamp,smooth,upperBound} from './types';

const W=1080,H=1920;
const RAIL_Y=1454;
const FLIGHT=2.65;
const SPEED=33;
const LANE_SLOPE=.087;
const MAX_STRIPS=170;
const SIZE=1/.23571429;
const HALF_PI=Math.PI/2;
const colorWhite=new Color('#e3dfd6');
const colorBlack=new Color('#232630');
const ink=new Color('#152234');
const ivory=new Color('#fff8e5');
const up=new Vector3(0,1,0);
const whiteTop=.037, blackTop=.565;


function mesh(n:number,geom:BoxGeometry|PlaneGeometry, material:MeshLambertMaterial|MeshBasicMaterial){
  const collection=new InstancedMesh(geom,material,n);
  collection.instanceMatrix.setUsage(DynamicDrawUsage);
  collection.frustumCulled=false;
  return collection;
}

function curveValue(points:number[][]|undefined,t:number) {
  if(!points?.length) return undefined;
  let a=0,b=points.length;
  while(a<b){const mid=(a+b)>>>1;if(points[mid][0]<=t)a=mid+1;else b=mid;}
  if(a===0)return 0;
  if(a===points.length)return points[a-1][1];
  const lo=points[a-1],hi=points[a];
  const amount=smooth((t-lo[0])/(hi[0]-lo[0]));
  return lo[1]+(hi[1]-lo[1])*amount;
}

export const Keyboard: React.FC<{timing:Timing;cameras:CameraTable;keyframes:KeyFrameTable}> = ({timing,cameras,keyframes})=>{
  const f=useCurrentFrame();
  const div=useRef<HTMLDivElement>(null);
  const update=useRef<((frame:number)=>void)|null>(null);
  const target=useRef(f);
  target.current=f;
  const {delayRender,continueRender,cancelRender}=useDelayRender();
  useLayoutEffect(()=>{
    const pause=delayRender('Load piano-gl key geometry');
    const parent=div.current!;
    let cleaned=false;
    let renderer:WebGLRenderer|undefined;
    const begin=async ()=>{
      // M2V supplies the MIDI-aligned lane events. Three.js renders the imported
      // piano-gl geometry and those lanes in the same perspective scene.
      const [gltf,haloMap]=await Promise.all([new GLTFLoader().loadAsync(staticFile('piano-key-meshes.glb')),new TextureLoader().loadAsync(staticFile('falloff.png'))]);
      if(cleaned)return continueRender(pause);
      const wmesh=gltf.scene.getObjectByName('WhiteKey') as Mesh;
      const bmesh=gltf.scene.getObjectByName('BlackKey') as Mesh;
      if(!wmesh?.geometry||!bmesh?.geometry)throw new Error('Piano source mesh missed a key type');
      const gmW=wmesh.geometry.clone().rotateY(-HALF_PI).scale(SIZE,SIZE,SIZE);
      const gmB=bmesh.geometry.clone().rotateY(-HALF_PI).scale(SIZE,SIZE,SIZE);
      // Cap thickness is from the asset. White-key cutouts remain physical.
      gmW.translate(0,-.42,0);
      gmB.translate(0,-.43,0);
      const scene=new Scene();
      const camera=new PerspectiveCamera(53,W/H,.18,245);
      renderer=new WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance',depth:true});
      renderer.outputColorSpace=SRGBColorSpace;
      renderer.setClearColor(0x000000,0);
      // The film is 1080p. GPU antialiasing works on a 1:1 render target.
      renderer.setSize(W,H,false);
      renderer.domElement.style.width='100%';
      renderer.domElement.style.height='100%';
      parent.appendChild(renderer.domElement);
      scene.add(new AmbientLight(0xf2f1ff,2.15));
      const light=new DirectionalLight(0xffead6,2.5);
      light.position.set(-12,25,3);
      scene.add(light);
      const shared=new MeshLambertMaterial({color:0xffffff});
      const white=new InstancedMesh(gmW,shared,whitePitches.length);
      const black=new InstancedMesh(gmB,shared,blackPitches.length);
      for(const obj of [white,black]){
        obj.instanceMatrix.setUsage(DynamicDrawUsage);
        obj.frustumCulled=false;
        scene.add(obj);
      }
      scene.add(new Group());
      const wood=new Mesh(new BoxGeometry(52.1,.63,7.23),new MeshLambertMaterial({color:0x302026}));
      wood.position.set(25.5,-.91,3.16);
      const walnut=new Mesh(new BoxGeometry(52.4,.40,7.35),new MeshLambertMaterial({color:0x201f2a}));
      walnut.position.set(25.5,-.545,3.25);
      const felt=new Mesh(new BoxGeometry(52.3,.065,.2),new MeshLambertMaterial({color:0x614045}));
      felt.position.set(25.5,-.003,-.09);
      const rim=new Mesh(new BoxGeometry(52.1,.055,.031),new MeshLambertMaterial({color:0x846c53}));
      rim.position.set(25.5,-.672,6.94);
      scene.add(wood,walnut,felt,rim);

      const strips=mesh(MAX_STRIPS,new BoxGeometry(1,1,1),new MeshBasicMaterial({color:0xffffff}));
      const cores=mesh(MAX_STRIPS,new BoxGeometry(1,1,1),new MeshBasicMaterial({color:0xffffff}));
      const lingering=mesh(40,new PlaneGeometry(1,1).rotateX(-HALF_PI),new MeshBasicMaterial({color:0xffffff,opacity:.48,transparent:true,depthWrite:false}));
      const halo=mesh(48,new PlaneGeometry(1,1).rotateX(-HALF_PI),new MeshBasicMaterial({
        color:0xffffff,map:haloMap,transparent:true,opacity:.44,depthWrite:false,blending:AdditiveBlending,
      }));
      halo.renderOrder=5;
      scene.add(strips,cores,lingering,halo);
      const furniture=new Object3D();
      const mx=new Matrix4();
      const pv=new Vector3();
      const colors=timing.sections.map(s=>[new Color(s.color),new Color(s.left)]);
      const open=[new Color(timing.opening.color),new Color(timing.opening.left)];
      const met=timing.notes;
      const starts=met.map(n=>n[0]);
      const trailing:number[]=[];
      for(const n of met)trailing.push(Math.max(n[7],trailing.length?trailing.at(-1)!:0));
      const lookupColor=(n:Note)=>n[6]<0?open[n[4]]:colors[n[6]][n[4]];
      const blend=new Color();
      const core=new Color();
      const flash=new Color();
      const pressed =new Map<number,{glow:number;color:Color;on:number;off:number}>();
      const set=(target:InstancedMesh,i:number,x:number,y:number,z:number,sx:number,sy:number,sz:number,rotation=0)=>{
        furniture.position.set(x,y,z);
        furniture.rotation.set(rotation,0,0);
        furniture.scale.set(sx,sy,sz);
        furniture.updateMatrix();
        target.setMatrixAt(i,furniture.matrix);
      };

      update.current=(frame)=>{
        if(!renderer)return;
        const t=frame/60;
        const cams=cameras[Math.min(frame,cameras.length-1)];
        const center=cams?.[0]??24;
        const span=cams?.[1]??34;
        camera.clearViewOffset();
        camera.position.set(center,16.7,27.6);
        camera.lookAt(center,0,-18);
        camera.updateMatrixWorld();
        pv.set(center,0,0).applyMatrix4(camera.matrixWorldInverse);
        camera.fov=2*Math.atan((span*H/W)/(2*-pv.z))*180/Math.PI;
        camera.updateProjectionMatrix();
        const origin=pv.set(center,0,0).project(camera);
        const y=(1-origin.y)*H/2;
        camera.setViewOffset(W,H,0,y-RAIL_Y,W,H);
        camera.updateMatrixWorld();

        pressed.clear();
        const from=upperBound(trailing,t-.23);
        const to=upperBound(starts,t+FLIGHT);
        let count=0;
        let trails=0;
        for(let j=from;j<to;j++){
          const n=met[j];
          const [on,off,p,v,,bar,,ped]=n;
          if(off<t-.16&&ped<t)continue;
          const x=pitchPosition[p];
          if(x===undefined||Math.abs(x-center)>span*.59)continue;
          const blackKey=isBlack(p);
          const y=blackKey?blackTop:whiteTop;
          const shade=lookupColor(n);
          if(on<=t+.0001){
            const age=t-on;
            const glow=t<=off?.66+.34*Math.exp(-age*11):t<off+.17?.51*(1-smooth((t-off)/.17)):
              t<ped?.095*(1-smooth((t-off)/Math.max(.14,ped-off))):0;
            if(glow>0&&(!pressed.has(p)||pressed.get(p)!.glow<glow)){
              pressed.set(p,{glow,color:shade,on,off});
            }
          }
          if(off>=t&&count<MAX_STRIPS){
            const low=-Math.max(0,off-t)*SPEED;
            const high=-Math.max(0,on-t)*SPEED;
            const length=Math.max(.45,high-low);
            const between=(low+high)*.5;
            const visibility=smooth((FLIGHT-(on-t))/.49);
            const wide=(blackKey?.34:.49)*(.88+v/205);
            set(strips,count,x,y+.10-between*LANE_SLOPE,between,wide,.105,length,Math.atan(LANE_SLOPE));
            set(cores,count,x,y+.166-between*LANE_SLOPE,between,wide*.56,.023,Math.max(.41,length-.06),Math.atan(LANE_SLOPE));
            const energy=(.43+v/175)*(.55+.45*visibility);
            blend.copy(ink).lerp(shade,Math.min(.94,energy));
            core.copy(blend).lerp(ivory,.24+.16*visibility);
            strips.setColorAt(count,blend);
            cores.setColorAt(count,core);
            count++;
          } else if(t>off&&t<ped&&trails<40) {
            const fade=(1-smooth((t-off)/(ped-off)));
            set(lingering,trails,x,y+.12,-.8*fade,.085,.4,1.9*fade);
            lingering.setColorAt(trails,blend.copy(ink).lerp(shade,.51*fade));
            trails++;
          }
        }
        strips.count=cores.count=count;
        lingering.count=trails;
        for(const group of [strips,cores,lingering]){
          group.instanceMatrix.needsUpdate=true;
          if(group.instanceColor)group.instanceColor.needsUpdate=true;
        }

        const keys=(list:number[],setMesh:InstancedMesh,defaultColor:Color)=>{
          for(let j=0;j<list.length;j++){
            const pitch=list[j];
            const state=pressed.get(pitch);
            const angle=curveValue(keyframes[pitch],t)??(state&&t<state.off ? -.055*smooth((t-state.on+.006)/.030):0);
            // Rotate the physical key around its rear pivot, independent of the
            // actor's piano prop. The same note controls light across the entire cap.
            furniture.position.set(pitchPosition[pitch],0,0);
            furniture.rotation.set(-angle,0,0);
            furniture.scale.set(1,1,1);
            furniture.updateMatrix();
            setMesh.setMatrixAt(j,furniture.matrix);
            flash.copy(defaultColor);
            if(state)flash.lerp(state.color,Math.min(.92,state.glow)*.84);
            setMesh.setColorAt(j,flash);
          }
          setMesh.instanceMatrix.needsUpdate=true;
          if(setMesh.instanceColor)setMesh.instanceColor.needsUpdate=true;
        };
        let halos=0;
        for(const [p,state] of pressed){
          if(state.glow<.20||halos===48)continue;
          const amp=state.glow;
          const y=isBlack(p)?blackTop:whiteTop;
          set(halo,halos,pitchPosition[p],y+.125,.48,1.58,1,2.72);
          halo.setColorAt(halos,blend.copy(state.color).multiplyScalar(.38+amp*.67));
          halos++;
        }
        halo.count=halos;
        halo.instanceMatrix.needsUpdate=true;
        if(halo.instanceColor)halo.instanceColor.needsUpdate=true;
        keys(whitePitches,white,colorWhite);
        keys(blackPitches,black,colorBlack);
        renderer.render(scene,camera);
      };
      update.current(target.current);
      continueRender(pause);
    };
    begin().catch(err=>cancelRender(err instanceof Error?err:new Error(String(err))));
    return ()=>{
      cleaned=true;
      update.current=null;
      if(renderer){renderer.domElement.remove();renderer.dispose();}
    };
  },[timing,cameras,keyframes,delayRender,continueRender,cancelRender]);
  useLayoutEffect(()=>{update.current?.(f);},[f]);
  return <div ref={div} style={{position:'absolute',inset:0,pointerEvents:'none'}} />;
};
