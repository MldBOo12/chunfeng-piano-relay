import {bundle} from '@remotion/bundler';
import {renderStill,selectComposition,renderMedia} from '@remotion/renderer';
import {existsSync,mkdirSync,readFileSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const home=fileURLToPath(new URL('../',import.meta.url));
let serve=process.env.DAYLIGHT_BUNDLE || path.join(home,'render/bundle');
const args=process.argv.slice(2);
const title=JSON.parse(readFileSync(path.join(home,'public/timing.json'),'utf8')).title;
const kind=args[0]??'test';
const browserExecutable=process.env.CHROMIUM_EXECUTABLE || '/usr/bin/chromium';
const chromiumOptions={gl:'angle-egl',enableMultiProcessOnLinux:true};
const browser={browserExecutable,chromiumOptions,logLevel:'warn'};
const prefix=path.join(home,'render');
if(kind==='build'||!existsSync(path.join(serve,'index.html'))){
  mkdirSync(serve,{recursive:true});
  serve=await bundle({entryPoint:path.join(home,'video/Film.tsx'),rootDir:home,publicDir:path.join(home,'public'),outDir:serve,enableCaching:false});
  console.log('Bundle:',serve);
  if(kind==='build')process.exit(0);
}
const id=kind==='cover-douyin'?'ZangHuaDouyinCover':kind==='cover'?'SacredCover':kind==='hud'?'SacredHUD':'SacredFilm';
const composition=await selectComposition({serveUrl:serve,id,...browser,timeoutInMilliseconds:45000});
if(kind==='hud'){
  await renderStill({serveUrl:serve,composition,output:path.join(home,'render/HUD-atlas.png'),imageFormat:'png',...browser});
  process.exit(0);
}
if(kind==='cover'||kind==='cover-douyin'){
  const filename=kind==='cover-douyin'?title+'-系列版封面-2160x2880.jpg':title+'-竖版封面-2160x3840.jpg';
  await renderStill({serveUrl:serve,composition,output:path.join(home,'../交付',filename),scale:2,imageFormat:'jpeg',jpegQuality:96,...browser});
  process.exit(0);
}
if(kind==='still'){
  for(const seconds of args.slice(1).map(Number)){
    const file=path.join(prefix,`check-${seconds}.jpg`);
    await renderStill({serveUrl:serve,composition,frame:Math.round(seconds*60),output:file,scale:.5,imageFormat:'jpeg',jpegQuality:93,...browser,timeoutInMilliseconds:45000});
    console.log('Still',file);
  }
  process.exit(0);
}
const start=args[1]?Math.round(Number(args[1])*60):0;
const end=args[2]?Math.round(Number(args[2])*60)-1:composition.durationInFrames-1;
const t=Date.now();
let previous=0;
const filename=kind==='test'?'render/test.mp4':`render/sequence-${start}-${end}.mp4`;
await renderMedia({
  serveUrl:serve,composition,frameRange:[start,end],outputLocation:path.join(home,filename),
  codec:'h264',colorSpace:'bt709',pixelFormat:'yuv420p',imageFormat:'jpeg',jpegQuality:94,
  videoBitrate:'11500k',encodingMaxRate:'11500k',encodingBufferSize:'23000k',x264Preset:'ultrafast',
  concurrency:2,disallowParallelEncoding:false,muted:true,gopSize:120,...browser,
  timeoutInMilliseconds:45000,
  onProgress:({renderedFrames,encodedFrames})=>{
    if(renderedFrames===end-start+1||renderedFrames>=previous+240){
      previous=renderedFrames;
      console.log('rendered',renderedFrames,'encoded',encodedFrames,'elapsed',Math.round((Date.now()-t)/1000));
    }
  },
});
console.log('Finished',filename,((Date.now()-t)/1000).toFixed(1),'seconds.');
