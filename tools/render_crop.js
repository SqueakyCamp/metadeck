// Second pass for build_maps.py: renders each overlay cropped to cache/frames.json (long side 900 px) into cache/maps_crop.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),zlib=require('zlib');
const C=path.join(__dirname,'../cache'),R=path.join(C,'rmrg_media'),fr=JSON.parse(fs.readFileSync(path.join(C,'frames.json')));
const all=fs.readdirSync(R,{recursive:true}).filter(f=>f.endsWith('.svgz'));
const name=f=>decodeURIComponent(f).replace('vectors-optimized/','').replace(/\.svgz$/,'.png');
(async()=>{const b=await chromium.launch();
await Promise.all([0,1,2].map(async k=>{const p=await b.newPage();for(let i=k;i<all.length;i+=3){
 const n=name(all[i]),f=fr[n];if(!f)continue;let s=fs.readFileSync(path.join(R,all[i]));if(s[0]===0x1f)s=zlib.gunzipSync(s);
 const d=await p.evaluate(async([d,[x,y,w,h]])=>{const im=new Image();im.src='data:image/svg+xml;base64,'+d;await im.decode();
  const k=900/Math.max(w,h),c=document.createElement('canvas');c.width=Math.round(w*k);c.height=Math.round(h*k);
  c.getContext('2d').drawImage(im,-x*k,-y*k,k,k*im.naturalHeight/im.naturalWidth);return c.toDataURL('image/png').slice(22)},[s.toString('base64'),f]);
 const o=path.join(C,'maps_crop',n);fs.mkdirSync(path.dirname(o),{recursive:true});fs.writeFileSync(o,Buffer.from(d,'base64'))}}));
await b.close()})()
