// Independent flat-lane check (R8 3x giant moth parameters @ ActionPlayRate=0.82).
// Positive slack means the target is in range during at least one contact sample.
function run(){
const smooth=(a,b,t)=>{let v=Math.max(0,Math.min(1,(t-a)/(b-a)));return v*v*(3-2*v)}
const rate=0.82
const attacks=[['ram',450,360,.45,.54,t=>144*smooth(.36,.52,t)],['sweep',480,445,.38,.38,t=>45*smooth(.26,.39,t)],['dive',780,460,.58,.71,t=>406*smooth(.4,.73,t)]]
let out=[]
for(const [name,range,base,start,end,offset] of attacks){
 let min=1e9,max=-1e9,fnMin=1,fnMax=0,count=0
 for(const fps of [15,20,24,25,30,45,50,60,90,100,120,144,165,240]){
   for(let partial=0;partial<100;partial++){
    let prev=0,first,margin;
    for(let i=1;i<=fps*2;i++){
      let t=((i-partial*.01)/fps)*rate
      if(t>=start&&prev<end){margin=base+offset(Math.min(t,name=='sweep'?t:end))-range;if(!first&&margin>=0)first=t}
      prev=t;
    }
    if(!first||margin<0)throw Error(name+' edge failed')
    min=Math.min(min,margin);max=Math.max(max,margin);fnMin=Math.min(fnMin,first);fnMax=Math.max(fnMax,first);count++
   }
 }
 out.push({name,simulations:count,worstSlack:min,bestSlack:max,firstPossible:fnMin,latestPossible:fnMax})
}
return out
}
console.log(JSON.stringify(run(),null,2))
