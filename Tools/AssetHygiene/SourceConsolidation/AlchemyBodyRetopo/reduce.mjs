// Independent reductions by physical component, never weld two props or material IDs.
// Each solver result selects original R3 corners, retaining UVs, normals and baked face colours.
import fs from "node:fs";
import { pathToFileURL } from "node:url";
import path from "node:path";
const [folder, modulePath, mode] = process.argv.slice(2);
const { MeshoptSimplifier: opt } = await import(pathToFileURL(modulePath));
await opt.ready;
if (!['accurate','balanced','distance'].includes(mode)) throw Error("Unknown geometry budget");
const file=fs.readFileSync(path.join(folder,'panels.bin'));
const base=file.byteOffset, bin=file.buffer;
let offset=0;
function take(T,n) { const result=new T(bin,base+offset,n);offset+=n*4;return result; }
const out=[[],[],[]], lineage=[];
const count=take(Uint32Array,1)[0];
for (let component=0;component<count;component++) {
    const [mat,n,faces]=take(Uint32Array,3);
    const corners=take(Uint32Array,n), xyz=take(Float32Array,n*3);
    const attributes=take(Float32Array,n*8), protectedVerts=take(Uint32Array,n);
    const tri=take(Uint32Array,faces*3);
    const entry={component,mat,faces,stages:[]};
    const fixture=mat===2;
    const glass=mat===6||mat===11;
    const fluid=mat>=7 && mat<=10;
    const small=faces<110;
    const [ratios,limit] = ({
        accurate: [fixture?(small?[.6,.3,.18]:[.29,.137,.06])
       :glass?[.55,.25,.12]:fluid?[.58,.28,.12]:mat===13?[.72,.38,.17]:[1,.6,.37], glass?[.022,.095,.30]:fluid?[.022,.09,.28]:[.030,.11,.33]],
        balanced: [fixture?(small?[.47,.23,.14]:[.208,.10,.041])
       :glass?[.46,.235,.106]:fluid?[.44,.235,.13]:mat===13?[.6,.30,.15]:[1,.56,.3], glass?[.029,.08,.24]:fluid?[.029,.08,.20]:[.037,.14,.38]],
        distance: [fixture?(small?[.29,.13,.04]:[.10,.046,.018])
       :glass?[.41,.15,.053]:fluid?[.43,.13,.045]:mat===13?[.52,.17,.06]:[.71,.34,.13], glass?[.040,.16,.46]:fluid?[.045,.18,.47]:[.065,.25,.70]]
    })[mode];
    const keep=mat===999||mat===3||mat===4||mat===5||faces<16;
    for (let i=0;i<3;i++) {
        const goal=Math.max(8,Math.round(faces*ratios[i]));
        const flags=["ErrorAbsolute","PreserveFolds","RegularizeLight"];
        if(i===0&&(mode==="accurate" || (mode==="balanced" && mat!==2)))flags.push("LockBorder");
        const locks=Uint8Array.from(protectedVerts,v=>(v===2||(!i&&v===1))?1:0);
        const [normal,uv,paint]=({
            accurate:[[.042,.022,.010][i], [.36,.13,.038][i], [.076,.023,.008][i]],
            balanced:[[.024,.016,.007][i], [.21,.10,.038][i], [.045,.018,.008][i]],
            distance:[[.025,.009,.005][i], [.15,.08,.032][i], [.039,.012,.006][i]]
        })[mode];
        const weights=[normal,normal,normal,uv,uv,paint,paint,paint];
        let result=tri, err=0;
        if(!keep&&goal<faces) {
            [result,err]=opt.simplifyWithAttributes(tri,xyz,3,attributes,8,weights,locks,3*goal,limit[i],flags);
            if(!result.length ||result.length%3)throw Error("Empty component "+component);
        }
        const output=Uint32Array.from(result,k=>corners[k]);
        out[i].push(Buffer.from(output.buffer));
        entry.stages.push({faces:result.length/3,error:err});
    }
    lineage.push(entry);
}
if(offset!==file.length)throw Error("Unconsumed input stream");
for(let i=0;i<3;i++) fs.writeFileSync(path.join(folder,"corners"+i+".bin"),Buffer.concat(out[i]),{flag:"wx"});
fs.writeFileSync(path.join(folder,"lineage.json"),JSON.stringify(lineage),{flag:"wx"});
