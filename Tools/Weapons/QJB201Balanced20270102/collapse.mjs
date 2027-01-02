// Index-only constrained edge collapse. Engine units are centimetres.
import fs from 'node:fs';
import path from 'node:path';
import { MeshoptSimplifier as simplifier } from '../../WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0/meshopt_simplifier.mjs';
await simplifier.ready;
const dir=process.argv[2],read=n=>fs.readFileSync(path.join(dir,n));
const vals=read('vertices.bin'),data=new Float32Array(vals.buffer,vals.byteOffset,vals.length/4);
const faces=read('source.bin'),idx=new Uint32Array(faces.buffer,faces.byteOffset,faces.length/4);
const nv=data.length/16,pos=new Float32Array(3*nv),attrs=new Float32Array(13*nv);
for(let j=0;j<nv;j++){
 pos.set(data.subarray(j*16,j*16+3),3*j);
 attrs.set(data.subarray(j*16+3,j*16+16),13*j);
}
const results=[];
for(const [level,ratio,cap,n,tex,lock,mode] of JSON.parse(read('policy.json'))){
 const locked=new Uint8Array(read(lock));
 if(locked.length!==nv || idx.length!==427285*3)throw Error("source stream mismatch");
 const flags=['ErrorAbsolute','PreserveFolds','RegularizeLight'];
 if(mode==='mount')flags.push('LockBorder');
 if(mode==='distance')flags.push('Permissive');
 const weights=[n,n,n,tex,tex,.1*tex,.1*tex,.1*tex,.1*tex,.1*tex,.1*tex,2*tex,2*tex];
 const [out,err]=simplifier.simplifyWithAttributes(idx,pos,3,attrs,13,weights,locked,3*Math.round(ratio*idx.length/3),cap,flags);
 fs.writeFileSync(path.join(dir,level+'.tri'),Buffer.from(out.buffer,out.byteOffset,out.byteLength));
 results.push({level,ratio,cap,triangles:out.length/3,error:err,vertices:new Set(out).size});
}
fs.writeFileSync(path.join(dir,'solver.json'),JSON.stringify(results,null,2));
console.log(JSON.stringify(results));
