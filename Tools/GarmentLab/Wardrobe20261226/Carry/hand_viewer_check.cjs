// Exercise the links and layer switches without a browser, game, or editor.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const dir=process.argv[2],index=JSON.parse(fs.readFileSync(path.join(dir,'index.json'),'utf8'));
const controls={},$=id=>controls[id]??=( {
  value:({level:'2',zoom:'111',bar:'50'})[id]||'',checked:true,style:{setProperty(){}},clientWidth:510,
  append(o){if(!this.value)this.value=o.value},replaceChildren(){},
  classList:{toggle(k){return this[k]=!this[k]}},
  getContext(){return {beginPath(){},moveTo(x,y){assert(Number.isFinite(x+y))},lineTo(){},stroke(){},closePath(){},fill(){}}}
});
function execute(file){
 const html=fs.readFileSync(path.join(dir,file),'utf8');
 const source=html.match(/<script>([\s\S]*?)<\/script>/)[1];
 const ctx=vm.createContext({document:{getElementById:$,addEventListener(){}},window:{},Option:function(t,v){this.value=v},atob,devicePixelRatio:1,requestAnimationFrame(f){f();return 0}});
 new vm.Script(source).runInContext(ctx)
}
execute('index.html');
let urls=new Set();
for(const kind of ['web','display']){
 $(kind).onclick();
 const group=index.filter(q=>q.kind===kind);
 for(let i=0;i<group.length;i++){
  const q=group[i];
  $('piece').value=String(i);$('piece').onchange();
  q.pairs.forEach(([a,frames],angle)=>frames.forEach((b,l)=>{
   $('angle').value=String(angle);$('angle').onchange();$('lod').value=String(l);$('lod').onchange();
   for(const [field,target] of [['before',a],['after',b]]){
    const url=$(field).src;
    assert(url.endsWith('/'+target+'.png'));assert(fs.existsSync(path.join(dir,url)));
    if(field==='after')urls.add(url)
   }
  }))
 }
}
assert.equal(urls.size,204);$('mode').onclick();$('mode').onclick();
for(const id of Object.keys(controls))delete controls[id];
execute('topology.html');
let n=0;
for(const q of index.filter(q=>q.kind==='web')){
 $('piece').value=q.key;
 for(let j=0;j<3;j++){
  $('level').value=String(j);$('level').oninput();
  assert.equal(parseInt($('b').textContent.split('　')[1].replace(/\D/g,'')),q.levels[j]);n++;
 }
}
assert.equal(n,42);console.log('HAND27_VIEWS',urls.size,n);
