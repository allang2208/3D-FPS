// Exercise the actual embedded catalogue and navigation without starting a browser.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const root=process.argv[2],file=path.join(root,'index.html'),source=fs.readFileSync(file,'utf8')
const script=source.split('<script>')[1].split('</script>')[0],ids=new Set([...source.matchAll(/id="([^"]+)"/g)].map(match=>match[1]))
class Element{
 constructor(){this.children=[];this.value='';this.style={setProperty(){}};this.classList={toggle(){return true}}}
 replaceChildren(...arr){this.children=arr;if(arr[0]?.value!=null)this.value=arr[0].value}
 append(...arr){this.children.push(...arr)}
}
const elements=Object.fromEntries(Array.from(ids,id=>[id,new Element()]))
const env={document:{getElementById:id=>elements[id],createElement:()=>new Element(),addEventListener(){}},
 Option:class{constructor(label,value){this.label=label;this.value=String(value)}}}
const encountered=new Set(),mapped=new Set(),links=[]
const test=(key,picture,src,dest,rows,which)=>{
 assert.ok(src.endsWith(picture+'.png'))
 assert.ok(dest.endsWith(picture+'.png'))
 assert.ok(src!==dest)
 if(!encountered.has(picture)){
  for(let file of [src,dest])assert.ok(fs.statSync(path.join(root,file)).size>2000)
  encountered.add(picture)
 }
 if(which==='files')mapped.add(key)
 assert.ok(rows>0)
}
vm.runInNewContext(script+`
for(const tab of tabs){
 choose(tab)
 for(let k=0;k<arr.length;k++){
  go(k)
  for(let key of arr[k]){
    if(tab==='files'){$('set').value=key;$('set').onchange()}
    for(let j=0;j<row.views.length;j++){
      $('view').value=String(j);$('view').onchange()
      test(k,row.pics[j],$('pre').src,$('post').src,$('details').children.length,tab)
    }
  }
 }
 $('next').onclick();$('back').onclick();$('style').onclick()
}`,{...env,test})
assert.equal(encountered.size,979);assert.equal(mapped.size,151)
console.log('CARRY_GALLERY_WITH_ARCHIVE',encountered.size,'camera pairs incl. historical',mapped.size,'original entries')
