// The carrier mesh and the combined display mesh have different seams and budgets.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const [folder, source, role] = process.argv.slice(2);
const {MeshoptSimplifier: solver} = await import(pathToFileURL(source));
await solver.ready;
const read=(stem,ctor)=>{
    const bytes=fs.readFileSync(path.join(folder,stem+".bin"));
    return new ctor(bytes.buffer,bytes.byteOffset,bytes.byteLength/ctor.BYTES_PER_ELEMENT);
};
const pos=read("pos",Float32Array),attributes=read("attr",Float32Array);
const stream=read("tri",Uint32Array), locks=read("locks",Uint8Array);
const output=[];
const pouch=role==="Pouch";
const targets=pouch?[100000,41500,15500,5400]:[87500,32500,13500,5350];
const limits=pouch?[.035,.115,.25,.53]:[.045,.14,.30,.64]; // centimeters, absolute metric
for(let i=0;i<4;i++){
    const normal=[.115,.057,.022,.012][i];
    const uv=[.8,.35,.14,.056][i];
    const flags=["Sparse","ErrorAbsolute","PreserveFolds","RegularizeLight"];
    // Respect UV wedges and keep open borders in the level nearest the camera.
    if(!i) flags.push("LockBorder");
    else flags.push("Permissive");
    const [packed,error] = solver.simplifyWithAttributes(stream,pos,3,attributes,5,
        [normal,normal,normal,uv,uv],locks,3*targets[i],limits[i],flags);
    if(!packed.length || !Number.isFinite(error)) throw Error("Invalid panel reduction");
    fs.writeFileSync(path.join(folder,"indices"+i+".bin"),packed,{flag:"wx"});
    output.push({triangles:packed.length/3,error,limit:limits[i]});
}
fs.writeFileSync(path.join(folder,"report.json"),JSON.stringify(output),{flag:"wx"});
