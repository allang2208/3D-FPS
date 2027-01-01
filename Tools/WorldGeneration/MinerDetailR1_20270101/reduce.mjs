// Index-only reductions from the full imported mesh for all distances.
// All lengths and meshoptimizer absolute-error settings are in Unreal cm.
import fs from 'node:fs';
import path from 'node:path';
import {MeshoptSimplifier as opt} from './meshoptimizer_1_3_0/meshopt_simplifier.mjs';
await opt.ready;
const [folder, asset] = process.argv.slice(2);
const src=fs.readFileSync(path.join(folder,asset+'.src'));
const primary=new Uint32Array(src.buffer,src.byteOffset,src.length/4);
if(primary[0]!==0x4d4e5231)throw new Error('unrecognized source');
let cursor=2;
const parts=[];
const skin=asset.startsWith('SK_WF2_'), pick=asset==='SM_RusticPickaxe';
const stage=asset.endsWith('Artisan')?'Artisan':asset.endsWith('Carpenter')?'Carpenter':'Smith';
const slots={
  Artisan:['shirt','trousers','apron','strap','boot','sole','brass','flax','lapel','tools','tools','thread'],
  Carpenter:['shirt','trousers','apron','strap','boot','sole','brass','thread','tools'],
  Smith:['shirt','trousers','apron','strap','boot','sole','brass','thread']
};
const budgets={
  // LOD0/1/2 target fractions per material zone. Avoid stripping narrow hems and raised trims.
  shirt:[.52,.20,.09],trousers:[.40,.145,.061],apron:[.43,.14,.055],
  strap:[.64,.145,.06],boot:[.46,.175,.069],sole:[.62,.14,.05],
  brass:[.55,.16,.06],flax:[.56,.20,.074],lapel:[.61,.22,.086],
  tools:[.50,.16,.065],thread:[.53,.12,.045],
  blade:[.34,.126,.048],handle:[.24,.074,.031],ore:[.34,.114,.034]
};
for(let i=0;i<primary[1];i++){
  const mat=primary[cursor++], n=primary[cursor++], faces=primary[cursor++];
  const v=new Float32Array(src.buffer,src.byteOffset+cursor*4,n*16);cursor+=n*16;
  const idx=primary.slice(cursor,cursor+3*faces);cursor+=3*faces;
  const type=skin?slots[stage][mat]:pick?(mat===0?'blade':'handle'):'ore';
  if(!budgets[type]||!n||!faces||idx.some(x=>x>=n))throw Error('source section mismatch');
  const pos=new Float32Array(n*3),stride=skin?11:5;
  const attr=new Float32Array(n*stride), lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x);
  for(let j=0;j<n;j++){
    pos.set(v.subarray(16*j,16*j+3),j*3);
    attr.set(v.subarray(16*j+3,16*j+8),j*stride);
    for(let d=0;d<3;d++){const x=pos[3*j+d];lo[d]=Math.min(lo[d],x);hi[d]=Math.max(hi[d],x);}
    // Six continuous projections of the four strongest bone weights help the metric
    // distinguish an elbow/knee blend from a planar region on the same panel.
    if(skin)for(let b=0;b<4;b++){
      const bone=v[16*j+8+b],w=v[16*j+12+b];
      for(let d=0;d<6;d++)attr[j*stride+5+d]+=w*Math.sin((bone+1)*[.63,1.13,2.03,2.49,3.68,4.91][d]);
    }
  }
  // Union per connected shell, including UV splits at the same point. No geometric welding.
  const parent=Int32Array.from({length:n},(_,j)=>j);
  const root=j=>{while(j!==parent[j]){parent[j]=parent[parent[j]];j=parent[j];}return j;};
  const link=(i,j)=>{i=root(i);j=root(j);if(i!==j)parent[Math.max(i,j)]=Math.min(i,j);};
  const byLoc=new Map();
  for(let j=0;j<n;j++){
    const key=pos[3*j]+','+pos[3*j+1]+','+pos[3*j+2];
    if(byLoc.has(key))link(j,byLoc.get(key));else byLoc.set(key,j);
  }
  for(let f=0;f<idx.length;f+=3){link(idx[f],idx[f+1]);link(idx[f],idx[f+2]);}
  const shells=new Map();
  for(let j=0;j<n;j++){
    const r=root(j);
    if(!shells.has(r))shells.set(r,{min:[j,j,j],max:[j,j,j],size:0});
    const shell=shells.get(r);
    for(let d=0;d<3;d++){
      if(pos[3*j+d]<pos[3*shell.min[d]+d])shell.min[d]=j;
      if(pos[3*j+d]>pos[3*shell.max[d]+d])shell.max[d]=j;
    }
  }
  for(let f=0;f<idx.length;f+=3)shells.get(root(idx[f])).size++;
  parts.push({mat,n,faces,type,pos,stride,attr,idx,lo,hi,shells,parent,root});
}
if(cursor!==primary.length)throw Error('trailing data');
const streams=[];
const emit=(...values)=>streams.push(Buffer.from(new Uint32Array(values).buffer));
emit(0x4d4e5232);
const stats=[];
for(let lod=0;lod<3;lod++){
  emit(parts.length);
  const details=[];
  for(const {mat,n,faces,type,pos,stride,attr,idx,lo,hi,shells,root} of parts){
    const lock=new Uint8Array(n);
    const extents=hi.map((x,d)=>x-lo[d]);
    const axis=extents.indexOf(Math.max(...extents));
    // Keep the bounds of every large part, including the head, ends and contact points
    // of the pick and all six extremal points of the scaled physics pickup.
    for(const s of shells.values()){
      if(!s.size)continue;
      if(pick || s.size>=[50,200,450][lod])for(const z of [...s.min,...s.max])lock[z]=1;
    }
    for(let i=0;i<n;i++){
      const u=(pos[3*i+axis]-lo[axis])/Math.max(1e-5,extents[axis]);
      if(!skin)for(let d=0;d<3;d++){
        if(pos[3*i+d]===lo[d]||pos[3*i+d]===hi[d])lock[i]=1;
      }
      if(lod===0){
        if(type==='blade'&&(u<.025||u>.975))lock[i]=1;
        if(type==='handle'&&[.28,.43,.60,.76].some(x=>Math.abs(u-x)<.006))lock[i]=1;
        if(type==='shirt'&&pos[3*i+2]>hi[2]-2.3)lock[i]=1;
        if((type==='apron'||type==='trousers')&&pos[3*i+2]<lo[2]+.55)lock[i]=1;
      }
    }
    const normal=skin?[.21,.10,.043][lod]:[.073,.04,.02][lod];
    const tex=skin?[.95,.42,.20][lod]:[.20,.085,.04][lod];
    const weights=[normal,normal,normal,tex,tex];
    if(skin)weights.push(...Array(6).fill([.75,.32,.16][lod]));
    const goal=Math.max(1,Math.round(faces*budgets[type][lod]))*3;
    const flags=['ErrorAbsolute','PreserveFolds'];
    // Scan-derived tools/rocks have thousands of open triangulation edges; locking
    // every one prevents reduction. Keep UV seams in close-ups and allow seam
    // collapse on the distant prop levels only; each shell keeps its own surface.
    if(skin && !lod)flags.push('LockBorder');
    if(!skin && lod)flags.push('Permissive');
    const trim=type==='strap'||type==='sole';
    const cap=(skin?[trim?.085:.20,.59,1.5]:pick?[.12,.29,.55]:[.123,.235,.47])[lod];
    const [simplified,error]=opt.simplifyWithAttributes(idx,pos,3,attr,stride,weights,lock,goal,cap,flags);
    // Restore missing small disconnected shells at arm's length. At distance
    // allow only subpixel features to disappear, never a whole material group.
    const alive=new Set();
    for(let f=0;f<simplified.length;f+=3)alive.add(root(simplified[f]));
    const restored=[];
    for(let f=0;f<idx.length;f+=3){
      const r=root(idx[f]);if(alive.has(r))continue;
      const shell=shells.get(r);
      const diameter=Math.max(...shell.max.map((v,d)=>pos[3*v+d]-pos[3*shell.min[d]+d]));
      if(!lod||pick||diameter>=(skin?[0,1.35,3.5]:[0,.28,.70])[lod]||!simplified.length)restored.push(idx[f],idx[f+1],idx[f+2]);
    }
    const count=(simplified.length+restored.length)/3;
    if(!count||count>faces||!Number.isFinite(error))throw Error('Invalid output '+type);
    emit(mat,n,count);
    streams.push(Buffer.from(simplified.buffer,simplified.byteOffset,simplified.byteLength),Buffer.from(new Uint32Array(restored).buffer));
    details.push({type,mat,faces,count,error,cap,shells:shells.size,restored:restored.length/3,lo,hi});
  }
  stats.push({lod,triangles:details.reduce((a,b)=>a+b.count,0),parts:details});
}
fs.writeFileSync(path.join(folder,asset+'.idx'),Buffer.concat(streams));
console.log(JSON.stringify(stats));
