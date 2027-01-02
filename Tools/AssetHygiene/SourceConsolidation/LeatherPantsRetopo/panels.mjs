// Rebuild the RealisticCutV3 contact surfaces from UE-rendered material partitions.
// Position, normal, tangent, UV, vertex paint and full skin weights are copied
// by the native tool from existing corners. No nearest-body projection.
import fs from 'node:fs';
import path from 'node:path';
import { MeshoptSimplifier as opt } from '../../../WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs';
await opt.ready;
const [folder, output, asset] = process.argv.slice(2);
const input=fs.readFileSync(path.join(folder,asset+'.src'));
const words=new Uint32Array(input.buffer,input.byteOffset,input.byteLength/4);
const rig=asset.startsWith('SK_');
const studio=asset==='SM_WearPart_d24634020894';
if(words[0]!==0x4c505331||words[1]!==6)throw Error("Unsupported source");
const zones=['walnut','reinforced','twill','lining','thread','buckle'];
const fractions=[
    [.31,.115,.043],[.42,.17,.075],[.41,.14,.055],
    [.135,.049,.019],[.50,.15,.052],[1,.42,.19]
];
const caps=[
    [.070,.210,.475],[.055,.15,.40],[.06,.17,.45],
    [.078,.225,.52],[.012,.055,.12],[.01,.033,.08]
];
const grab=(p,i)=>[p[i*3],p[i*3+1],p[i*3+2]];
const diff=(a,b)=>a.map((x,i)=>x-b[i]);
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const cross=([a,b,c],[d,e,f])=>[b*f-c*e,c*d-a*f,a*e-b*d];
const average=ps=>[0,1,2].map(d=>ps.reduce((sum,v)=>sum+v[d],0)/ps.length);
let cursor=2;
const parts=[];
const freqs=[.271,.643,1.109,1.627,2.036,2.485,3.687,4.918];
for(let index=0;index<6;index++) {
    const mat=words[cursor++], n=words[cursor++], faces=words[cursor++];
    if(index!==mat||!n||!faces)throw Error('Unexpected material order');
    const v=new Float32Array(input.buffer,input.byteOffset+cursor*4,n*16);
    cursor+=n*16;
    const idx=words.slice(cursor,cursor+3*faces);
    cursor+=3*faces;
    if(idx.some(k=>k>=n))throw Error('Corrupt corner stream');
    const pos=new Float32Array(3*n), stride=rig?13:5,attr=new Float32Array(stride*n);
    const lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x);
    const used=new Uint8Array(n);
    for(const i of idx)used[i]=1;
    const parent=Int32Array.from({length:n},(_,i)=>i);
    const root=i=>{while(i!==parent[i]){parent[i]=parent[parent[i]];i=parent[i];}return i};
    function join(i,j){i=root(i);j=root(j);if(i!==j)parent[Math.max(i,j)]=Math.min(i,j);}
    const byPoint=new Map(),same=new Int32Array(n);
    for(let i=0;i<n;i++){
        if(!used[i])continue;
        pos.set(v.subarray(16*i,16*i+3),3*i);
        attr.set(v.subarray(16*i+3,16*i+8),stride*i);
        if(rig)for(let b=0;b<4;b++){
            let w=v[i*16+12+b], id=v[i*16+8+b];
            if(!w)continue;
            for(let c=0;c<freqs.length;c++)attr[i*stride+5+c]+=w*Math.sin((1+id)*freqs[c]);
        }
        for(let d=0;d<3;d++){
            if(!Number.isFinite(pos[i*3+d]))throw Error('Invalid point');
            lo[d]=Math.min(lo[d],pos[i*3+d]);hi[d]=Math.max(hi[d],pos[i*3+d]);
        }
        const key=pos[3*i]+','+pos[3*i+1]+','+pos[3*i+2];
        if(byPoint.has(key))join(i,byPoint.get(key));else byPoint.set(key,i);
        same[i]=byPoint.get(key);
    }
    // MeshDescription often stores a separate wedge on every triangle. Work
    // on chart islands rather than independent faces. An original corner
    // represents only the same UV, skin and near-parallel normal field.
    if(mat!==4 || studio){
        const first=new Int32Array(n).fill(-1), next=new Int32Array(n).fill(-1);
        const remap=new Uint32Array(n);
        for(let i=0;i<n;i++){
            if(!used[i])continue;
            const pt=same[i],a=16*i;
            let j=first[pt];
            while(j!==-1){
                const b=16*j;
                if(v[a+6]===v[b+6]&&v[a+7]===v[b+7]&&
                   v[a+3]*v[b+3]+v[a+4]*v[b+4]+v[a+5]*v[b+5]>.9962){
                    let match=true;
                    if(rig)for(let k=8;k<16;k++)if(v[a+k]!==v[b+k]){match=false;break;}
                    if(match)break;
                }
                j=next[j];
            }
            if(j===-1){next[i]=first[pt];first[pt]=i;j=i;}
            remap[i]=j;
        }
        used.fill(0);
        for(let i=0;i<idx.length;i++){idx[i]=remap[idx[i]];used[idx[i]]=1;}
    }
    for(let t=0;t<idx.length;t+=3){
        join(idx[t],idx[t+1]);join(idx[t],idx[t+2]);
    }
    const shells=new Map();
    for(let i=0;i<n;i++){
        if(!used[i])continue;
        const j=root(i);
        if(!shells.has(j))shells.set(j,{low:[i,i,i],high:[i,i,i],size:0,tri:[]});
        const s=shells.get(j);
        for(let d=0;d<3;d++){
            if(pos[3*i+d]<pos[3*s.low[d]+d])s.low[d]=i;
            if(pos[3*i+d]>pos[3*s.high[d]+d])s.high[d]=i;
        }
    }
    for(let t=0;t<idx.length;t+=3){
        const s=shells.get(root(idx[t]));s.size++;
        if(mat===4)s.tri.push(idx[t],idx[t+1],idx[t+2]);
    }
    parts.push({mat,n,faces,pos,stride,attr,idx,lo,hi,shells,same,root,v,used});
}
if(cursor!==words.length)throw Error("Source layout mismatch");

// Preserve coincident material cuts as one interface at every distance.
// Each section is simplified independently, so unconstrained skin seams
// could open under flexion even if both simplifications fit the same budget.
const cutPoints=new Map();
for(const p of parts.slice(0,4)){
    p.contact=new Uint8Array(p.n);
    for(let i=0;i<p.n;i++){
        if(!p.used[i])continue;
        const key=p.pos[3*i]+','+p.pos[3*i+1]+','+p.pos[3*i+2];
        if(cutPoints.has(key)){
            const [other,j]=cutPoints.get(key);
            if(other!==p){other.contact[j]=1;p.contact[i]=1;}
        }else cutPoints.set(key,[p,i]);
    }
}
cutPoints.clear();

// RealisticCutV3 creates each raised stitch as two end fans and four
// four-sided rings. Reuse the end centres below the leather as tapered tips.
// Keep both raised middle rings at LOD0. Never thin the stitch spacing.
function threadIndices(p,lod){
    const {shells,same,v,pos}=p;
    const result=[];
    let solved=0, kept=0;
    for(const shell of shells.values()){
        const tri=shell.tri;
        if(shell.size!==32){result.push(...tri);kept++;continue;}
        const centers=[],vertices=new Map();
        for(let k=0;k<tri.length;k+=3){
            const corners=tri.slice(k,k+3);
            const tip=corners.find(i=>v[16*i+6]===.5 && v[16*i+7]===.5);
            if(tip!=null){
                if(!centers.some(i=>same[i]===same[tip]))centers.push(tip);
            }else for(const i of corners)vertices.set(same[i],i);
        }
        if(centers.length!==2||vertices.size!==16){
            result.push(...tri);kept++;continue;
        }
        const sides=[...vertices.values()].sort((i,j)=>v[16*i+6]-v[16*j+6]);
        const inner=sides.slice(4,12);
        const p0=grab(pos,centers[0]),p1=grab(pos,centers[1]);
        const delta=diff(p1,p0);
        if(!lod){
            const ring=new Set(inner.map(i=>same[i]));
            const reroute=i=>{
                if(ring.has(same[i]))return i;
                return dot(diff(grab(pos,i),p0),delta)<.5*dot(delta,delta)?centers[0]:centers[1];
            };
            const out=[];
            for(let t=0;t<tri.length;t+=3){
                const a=reroute(tri[t]),b=reroute(tri[t+1]),c=reroute(tri[t+2]);
                if(a!==b&&a!==c&&b!==c)out.push(a,b,c);
            }
            if(out.length!==48){result.push(...tri);kept++;continue;}
            result.push(...out);
        }else{
            const ring=inner.slice(0,4).sort((i,j)=>v[16*i+7]-v[16*j+7]);
            const center=average(ring.map(i=>grab(pos,i)));
            const normal=diff(center,p0.map((x,c)=>x+.5*delta[c]));
            const dir=cross(delta,normal);
            const side=ring.slice().sort((a,b)=>dot(diff(grab(pos,a),grab(pos,b)),dir));
            const crown=ring.slice().sort((a,b)=>dot(diff(grab(pos,b),grab(pos,a)),normal))[0];
            let peak=ring.find(i=>i!==side[0]&&i!==side[3]&&i===crown);
            if(peak==null)peak=side[1];
            const face=(a,b,c,n)=>{
                const d=cross(diff(grab(pos,b),grab(pos,a)),diff(grab(pos,c),grab(pos,a)));
                if(dot(d,n)<0)result.push(a,b,c);else result.push(a,c,b);
            };
            if(lod===1){
                const diamond=[side[0],peak,side[3]];
                for(const end of centers)for(let i=0;i<3;i++){
                    const a=diamond[i], b=diamond[(i+1)%3];
                    let outward=diff(average([grab(pos,a),grab(pos,b)]),average(diamond.map(j=>grab(pos,j))));
                    face(end,a,b,outward);
                }
            }else{
                face(centers[0],side[0],side[3],normal);
                face(centers[1],side[0],side[3],normal);
            }
        }
        solved++;
    }
    return {indices:new Uint32Array(result),solved,kept,error:null};
}

function simplify(p,lod){
    const {mat,n,faces,pos,stride,attr,idx,shells,root,lo,hi,used}=p;
    if(mat===4&&!studio){
        const solved=threadIndices(p,lod);
        if(solved.solved>shells.size*.80)return solved;
    }
    if(mat===5&&!lod)return {indices:idx,error:0};
    const locks=new Uint8Array(n);
    for(const shell of shells.values()){
        if(shell.size>=[48,120,350][lod])
            for(const i of [...shell.low,...shell.high])locks[i]=1;
    }
    // Lock all donor extrema for collision parity, plus the skin contact
    // belt, ankle seam and a narrow band along the rear knee at arm's length.
    const zLo=Math.min(...parts.map(o=>o.lo[2])), zHi=Math.max(...parts.map(o=>o.hi[2]));
    for(let i=0;i<n;i++){
        if(!used[i])continue;
        if(p.contact?.[i])locks[i]=1;
        for(let k=0;k<3;k++)if(pos[3*i+k]===lo[k]||pos[3*i+k]===hi[k])locks[i]=1;
        if(!lod && rig && mat!==4){
            const z=pos[3*i+2];
            if(z>zHi-5.1||z<zLo+1.1)locks[i]=1;
        }
    }
    const normal=[.12,.046,.018][lod],uv=[.55,.19,.05][lod];
    const weights=[normal,normal,normal,uv,uv];
    if(rig)weights.push(...Array(freqs.length).fill([.56,.195,.08][lod]));
    const goal=3*Math.max(1,Math.round(faces*(studio?[.79,.32,.12][lod]:fractions[mat][lod])));
    const cap=caps[mat][lod];
    const flags=['Sparse','ErrorAbsolute','PreserveFolds','RegularizeLight'];
    if(!lod&&mat!==4)flags.push('LockBorder');
    else flags.push('Permissive');
    const [stream,error]=opt.simplifyWithAttributes(idx,pos,3,attr,stride,weights,locks,goal,cap,flags);
    if(!Number.isFinite(error))throw Error('metric');
    const alive=new Set();for(let i=0;i<stream.length;i+=3)alive.add(root(stream[i]));
    const back=[];
    for(let i=0;i<idx.length;i+=3){
        const j=root(idx[i]); if(alive.has(j))continue;
        const shell=shells.get(j);
        const width=Math.max(...shell.low.map((v,d)=>pos[3*shell.high[d]+d]-pos[3*v+d]));
        if(!lod||width>=[0,.55,1.6][lod]||!stream.length)back.push(idx[i],idx[i+1],idx[i+2]);
    }
    const indices=new Uint32Array(stream.length+back.length);
    indices.set(stream);indices.set(back,stream.length);
    return {indices,error,restored:back.length/3,locked:locks.reduce((a,b)=>a+b,0)};
}
const body=[];
const put=(...a)=>body.push(Buffer.from(new Uint32Array(a).buffer));
put(0x4c505332);
const stats=[];
for(let lod=0;lod<3;lod++){
    put(parts.length);
    const detail=[];
    for(const p of parts){
        const {indices,...metrics}=simplify(p,lod);
        const count=indices.length/3;
        if(!count||count>p.faces||!Number.isInteger(count)||indices.some(v=>v>=p.n))throw Error('bad triangle mapping');
        put(p.mat,p.n,count);
        body.push(Buffer.from(indices.buffer,indices.byteOffset,indices.byteLength));
        detail.push({zone:zones[p.mat],source:p.faces,count,components:p.shells.size,bounds:[p.lo,p.hi],...metrics});
    }
    stats.push({lod,triangles:detail.reduce((total,r)=>total+r.count,0),detail});
}
if(stats[1].triangles>=stats[0].triangles||stats[2].triangles>=stats[1].triangles)throw Error('Non-decreasing geometry');
fs.mkdirSync(output,{recursive:true});
fs.writeFileSync(path.join(output,asset+'.idx'),Buffer.concat(body),{flag:'wx'});
fs.writeFileSync(path.join(output,asset+'.json'),JSON.stringify(stats,null,2),{flag:'wx'});
console.log(asset,stats.map(q=>q.triangles),stats.map(q=>q.detail[4].count));
