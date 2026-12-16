/* node print.cjs <folio source> <review folder> <Edge executable> */
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const deco=require('../Engraved/ornaments.cjs'),field=require('./field.cjs');
const [src,review,edge]=process.argv.slice(2);
const root=path.resolve(__dirname,'../../../../..'), data=path.join(root,'Content/ColdSteelData');
const read=(...p)=>fs.readFileSync(path.join(...p),'utf8').replace(/^\uFEFF/,'');
const url=(...p)=>pathToFileURL(path.join(...p)).href;
const table=name=>JSON.parse(read(data,name+'.json'));
const items=table('items'),copy=JSON.parse(read(__dirname,'copy.json'));
const rows=table('tailoring-recipes').recipes,recipes=Object.fromEntries(rows.map(r=>[r.output,r]));
const metals=table('forging-recipes').metals,fabrics=table('tailoring-fabrics').fabrics;
const hides=table('tactical-designs').leather_tiers;
const fonts=path.join(root,'Content/UI/CookingManual/Fonts');
const files={paper:url(path.dirname(src),'20261212-Engraved','Art','Vellum.png'),
    regular:url(fonts,'LXGWWenKai-Regular.ttf'),medium:url(fonts,'LXGWWenKai-Medium.ttf')};
const css=read(__dirname,'../Engraved/layout.css').replace(/%%(\w+)%%/g,(_,k)=>files[k])+
    read(__dirname,'../Tactical/layout.css')+read(__dirname,'layout.css');
const pad=x=>String(x).padStart(2,'0');
const icon=(id)=>'<img src="'+url(data,items[id].ue_icon||items[id].icon)+'" alt="'+items[id].name+'">';
const pages=Object.keys(copy).map((id,idx)=>{
    const v=items[id],r=recipes[id],plan=items['craft_plan_'+r.id];
    const cols=v.bagCompartmentColumns??6,rows=v.bagCompartmentRows??6;
    if(plan.craft_deferred||plan.craft_output!==id||v.bagCompartmentCells!==cols*rows)throw Error(id);
    return {id,idx,name:v.name,station:plan.craft_station,cols,rows,extra:v.bagExtraCells,pocket:cols*rows,
            total:v.bagExtraCells+cols*rows,r,...copy[id]};
});
function foot(p,side){
    // Companion proofs assume the steel sample is the only earlier illustrated spread.
    return '<footer><span>设计图册　·　'+(side?'容量与工艺':'背包图稿')+'</span></footer>'+
        (side?'':'<span class="runtime back">‹ 返回分目</span>')+
        '<span class="runtime folio">'+pad(5+p.idx*2+side)+'</span>';
}
function heading(title,meta,ink){
    const seal='<svg viewBox="0 0 120 120">'+deco.rosette(60,60,116,ink)+'</svg>';
    return '<h2 class="heading">'+seal+title+'<small>'+meta+'</small></h2>';
}
function bill(r){
    const cell=(id,name,count)=>'<div class="mat"><div>'+icon(id)+'<b>× '+count+'</b></div><span>'+name+'</span></div>';
    const metal=r.metal_count?cell(metals[0].item,'金属锭',r.metal_count):'';
    return '<div class="materials">'+cell(hides[0],'皮革',r.leather_count)+metal+cell(fabrics[0].item,'面料',1)+
           r.inputs.map(a=>cell(a.item,items[a.item].name,a.count)).join('')+'</div>';
}
function choices(r){
    const group=(label,list)=>'<div class="choice"><b>'+label+'</b><div>'+list.join('<em>·</em>')+'</div></div>';
    const line=ids=>ids.map(id=>items[id].name);
    const fabric=line(fabrics.map(f=>f.item));
    const metal=r.metal_count?group('金属锭',line(metals.map(m=>m.item))):'';
    return '<div class="sewing">'+group('皮革',line(hides))+metal+
        '<div class="choice"><b>面料</b><div>'+[fabric.slice(0,3),fabric.slice(3)].map(a=>a.join('　·　')).join('<br>')+'</div></div></div>';
}
function packing(p){
    const box=(label,cols,rows,size,ink)=>'<div class="compartment"><h3 style="color:'+ink+'">'+label+'</h3>'+
        '<div class="cells">'+field.lattice(cols,rows,size,ink)+'</div><div class="dims">'+cols+' × '+rows+'　共 '+cols*rows+' 格</div></div>';
    return '<div class="packing">'+heading('收纳布局','每小格对应 1 格空间',p.ink)+
        '<div class="plans">'+box('主包新增',18,p.extra/18,17,'#254c50')+box('独立夹层',p.cols,p.rows,17,'#854429')+'</div>'+
        '<div class="total"><span>主包 +'+p.extra+' 格　·　夹层 '+p.pocket+' 格</span><strong>合计新增 '+p.total+' 格</strong></div>'+
        '<div class="craft">裁剪成绩只影响工艺评级，背包容量固定。</div></div>';
}
function spread(p){
    const title='<div class="title"><div class="eyebrow">卷五　·　背包　／　图 '+pad(p.idx+1)+'</div><h1>'+p.name+'</h1>'+
        '<div class="subhead">'+p.subtitle+'</div></div>'+deco.separator();
    const left=title+'<div class="plate">'+field.survey(p.idx,p.ink)+icon(p.id)+'</div>'+
        '<div class="logline">'+p.note+'</div><div class="field"><h3>'+p.feature+field.stitching(p.ink)+'</h3><p>'+p.intro+'</p></div>'+foot(p,0);
    const right='<div class="headrow"><div><div class="eyebrow detail-head">图稿详录　·　'+p.name+'</div><h1>概览</h1></div>'+deco.compass()+'</div>'+
        deco.separator()+'<div class="facts"><div>装备部位<b>背包</b></div><div>制作地点<b>'+p.station+'</b></div></div>'+
        heading('制作用料',p.r.metal_count?'皮革须同级，金属锭须同种':'皮革须同级，面料任选一种',p.ink)+bill(p.r)+choices(p.r)+packing(p)+foot(p,1);
    return '<main class="spread tac bag '+(p.r.metal_count?'':'hide-only')+'" id="p'+p.idx+'" style="--accent:'+p.ink+'">'+deco.engraving()+
        '<section class="leaf left">'+left+'</section><section class="leaf right">'+right+'</section></main>';
}
const html=(style,content)=>'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>设计图册 · 卷五 · 背包</title><style>'+style+'</style><body>'+content+'</body></html>';
async function ready(page,file){
    await page.goto(url(file));
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()));});
}
async function main(){
    const out=path.join(src,'Spreads');fs.mkdirSync(out,{recursive:true});fs.mkdirSync(review,{recursive:true});
    const book=path.join(src,'Backpacks.html');
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--no-first-run','--disable-background-networking']});
    try{
        const plates=[];
        if(process.argv.includes('--proofs-only'))plates.push(...JSON.parse(read(src,'plates.json')));
        else{
            fs.writeFileSync(book,html(css,pages.map(spread).join('')));
            const page=await browser.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
            await ready(page,book);
            for(const p of pages){
                const name='T_Workshop_'+p.id,proof=pad(p.idx+1)+'_'+p.id.replace(/^ue_/,'')+'.jpg';
                const node=page.locator('#p'+p.idx);
                await node.screenshot({path:path.join(out,name+'.png')});
                await node.evaluate(el=>el.classList.add('proof'));
                await node.screenshot({path:path.join(review,proof),type:'jpeg',scale:'css',quality:96});
                plates.push({name,output:p.id,proof,title:p.name});
                console.log('PRINT',name);
            }
            fs.writeFileSync(path.join(src,'plates.json'),JSON.stringify(plates,null,2));
            await page.pdf({path:path.join(review,'BackpacksFolio.pdf'),printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false});
            await page.close();
        }
        await require('./proofs.cjs')({browser,plates,pages,src,review,html,url,files,ready,pad,icon});
    }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
