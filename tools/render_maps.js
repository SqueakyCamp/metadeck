// Renders every RMRG overlay (SVG) to cache/maps_png/<same path>.png, 1400 px wide, transparent. Skips existing.
// Run: NODE_PATH=~/.local/share/playwright-mcp/node_modules node tools/render_maps.js
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),zlib=require('zlib');
const R=path.join(__dirname,'../cache/rmrg_media'),O=path.join(__dirname,'../cache/maps_png');
const out=f=>path.join(O,decodeURIComponent(f).replace('vectors-optimized/','').replace(/\.svgz$/,'.png'));
const todo=fs.readdirSync(R,{recursive:true}).filter(f=>f.endsWith('.svgz')&&!fs.existsSync(out(f)));
(async()=>{const b=await chromium.launch();
await Promise.all([0,1,2].map(async k=>{const p=await b.newPage();for(let i=k;i<todo.length;i+=3){
 let s=fs.readFileSync(path.join(R,todo[i]));if(s[0]===0x1f)s=zlib.gunzipSync(s);
 const d=await p.evaluate(async d=>{const im=new Image();im.src='data:image/svg+xml;base64,'+d;await im.decode();
  const c=document.createElement('canvas');c.width=1400;c.height=Math.round(1400*im.naturalHeight/im.naturalWidth);c.getContext('2d').drawImage(im,0,0,c.width,c.height);return c.toDataURL('image/png').slice(22)},s.toString('base64'));
 fs.mkdirSync(path.dirname(out(todo[i])),{recursive:true});fs.writeFileSync(out(todo[i]),Buffer.from(d,'base64'))}}));
await b.close();console.log('rendered',todo.length)})()
