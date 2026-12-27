/* node print.cjs <source folder> <review folder> <Edge executable> [Magic|Heavy|Marksman|Work] */
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const deco=require('../Engraved/ornaments.cjs');
const [src,review,edge,edition]=process.argv.slice(2);
const volumes={Tactical:'战术',Magic:'魔法',Heavy:'重甲',Marksman:'射手',Work:'工作'};
const bookName=edition||'Tactical',family=volumes[bookName];
if(!family)throw Error('Unknown armour volume '+bookName);
const magic=edition==='Magic',heavy=edition==='Heavy',marksman=edition==='Marksman',work=edition==='Work';
const copyDir=path.join(__dirname,'..',bookName);
const root=path.resolve(__dirname,'../../../../..'), data=path.join(root,'Content/ColdSteelData');
const read=(...p)=>fs.readFileSync(path.join(...p),'utf8').replace(/^\uFEFF/,'');
const url=(...p)=>pathToFileURL(path.join(...p)).href;
const table=n=>JSON.parse(read(data,n+'.json'));
const items=table('items'),combat=table('source-combat-items'),copy=JSON.parse(read(copyDir,'copy.json'));
const tactical=table('tactical-designs'),tailor=table('tailoring-recipes');
// Reuse leather tiers only. Sections without a belt never inherit the tactical one.
const designs=bookName==='Tactical'?tactical:{leather_tiers:tactical.leather_tiers,...table(bookName.toLowerCase()+'-designs')};
const recipes=Object.fromEntries(tailor.recipes.map(r=>[r.output,r]));
const metals=table('forging-recipes').metals,fabrics=table('tailoring-fabrics').fabrics;
const paper=url(path.dirname(src),'20261212-Engraved','Art','Vellum.png');
const fonts=path.join(root,'Content/UI/CookingManual/Fonts');
const files={paper,regular:url(fonts,'LXGWWenKai-Regular.ttf'),medium:url(fonts,'LXGWWenKai-Medium.ttf')};
const css=read(__dirname,'../Engraved/layout.css').replace(/%%(\w+)%%/g,(_,k)=>files[k])+read(__dirname,'layout.css')+(bookName!=='Tactical'?read(copyDir,'layout.css'):'');
const pad=x=>String(x).padStart(2,'0'),pct=v=>Math.round(v*1000)/10+'%';
const number=v=>Math.round(v*10000)/10000;
const icon=(id,cls='')=>'<img class="'+cls+'" src="'+url(data,items[id].ue_icon||items[id].icon)+'" alt="'+items[id].name+'">';
const slots=['头部','上身','下身','手套','鞋靴'];
const seal='<svg viewBox="0 0 120 120">'+deco.rosette(60,60,116)+'</svg>';
const heading=(name,meta)=>'<h2 class="heading">'+seal+name+'<small>'+meta+'</small></h2>';
const label=(name,value,cls='')=>'<div class="'+cls+'"><span>'+name+'</span><b>'+value+'</b></div>';
const head=(subtitle,main)=>'<div class="headrow"><div><div class="eyebrow detail-head">'+subtitle+'</div><h1>'+main+'</h1></div>'+deco.compass()+'</div>'+deco.separator();
const title=(name,sub)=>'<div class="title"><div class="eyebrow">卷四　·　防具　／　'+family+'</div><h1>'+name+'</h1><div class="subhead">'+sub+'</div></div>'+deco.separator();
const leaf=(side,body)=>'<section class="leaf '+side+'">'+body+'</section>';
const pages=[],collections=[];
for(const [j,group] of designs.sets.entries()){
    const start=pages.length;
    const plan=items['craft_plan_tailor_set_'+group.id];
    if(!plan||JSON.stringify(plan.craft_outputs)!==JSON.stringify(group.pieces))throw Error('Set catalog mismatch '+group.id);
    const entry={start,group,order:j+1};
    collections.push(entry);
    pages.push({...entry,idx:start,id:'set_'+group.id,name:group.name});
    group.pieces.forEach((id,i)=>pages.push({...entry,idx:start+i+1,part:i,id,name:items[id].name}));
}
if(designs.belt)pages.push({id:designs.belt,name:items[designs.belt].name,idx:pages.length,order:collections.length+1,belt:true});
const folio=idx=>5+2*idx;
function foot(p,side){
    const part=p.part!==undefined;
    const word=side?(part||p.belt?'属性与工艺':'分件索引'):p.belt?'独立图稿':part?'分件图稿':'套装总览';
    const back=part?'<a href="#p'+p.start+'">‹ 返回套装</a>':'‹ 返回分目';
    return '<footer><span>设计图册　·　'+word+'</span></footer>'+
        (side?'':'<span class="runtime back">'+back+'</span>')+'<span class="runtime folio">'+pad(folio(p.idx)+side)+'</span>';
}
function axes(){
    if(work)return require('../Work/pattern.cjs')(deco);
    if(marksman)return require('../Marksman/woodland.cjs')(deco);
    if(heavy)return require('../Heavy/armorial.cjs')(deco);
    if(magic)return require('../Magic/celestial.cjs')(deco);
    let s='<svg class="axes" viewBox="-336 -300 672 600" stroke="#89633b" stroke-width="1.3" fill="none">';
    s+='<circle r="236"/><circle r="244"/><circle r="202" stroke-dasharray="4 6"/><path stroke-dasharray="26 6 5 5" d="M0 -280V280 M-318 0H318 M-178 -178L178 178M178 -178L-178 178"/>';
    for(let i=0;i<120;i++)s+='<path transform="rotate('+3*i+')" d="M0 -236v'+(i%10?i%5?5:10:19)+'"/>';
    s+='<path d="M-278 -126V-220H-184M278 -126V-220H184M-278 126V220H-184M278 126V220H184"/>';
    for(const x of [-278,278])for(const y of [-220,220])s+=deco.star(x,y,13);
    return s+deco.star(0,-244,21)+deco.star(0,244,21)+'</svg>';
}
function overview(p){
    const g=p.group,ids=g.pieces;
    const pos=[[160,104],[303,45],[557,352],[134,451],[365,508]];
    const art=ids.map((id,i)=>icon(id,i===1?'chest':'piece-'+i)).join('');
    const nums=pos.map(([x,y],i)=>'<span class="number" style="left:'+x+'px;top:'+y+'px">'+pad(i+1)+'</span>').join('');
    const buff=bonuses(ids[1]);
    const left=title(g.name,'套装图稿 '+pad(p.order)+'　·　五件套')+
      '<div class="flat">'+axes()+art+nums+'<p>'+copy[g.id].label+'</p></div>'+
      '<div class="setbuff"><h3>'+seal+'套装加成<small>穿齐五件生效</small></h3><div class="setstats '+(g.id==='blue_mage'?'two':'')+'">'+buff+'</div>'+
      (heavy?'<div class="inscription">'+copy[g.id].note+'</div>':'')+'</div>'+foot(p,0);
    return leaf('left',left)+leaf('right',pieceIndex(g,ids,p));
}
function bonuses(body){
    return combat[body].setBonusDesc.split('获得').pop().split('：').pop().replace(/。$/,'').split(/[、，]/).map(s=>{
        const m=s.trim().match(/^(.+?)\s*([+\-−]\d+(?:\.\d+)?%)$/);
        if(!m)throw Error('Bad trait '+s);
        return label(m[1].replace('ADS 瞄准时间','瞄准时间').replace('负面状态持续时间','负面状态时长'),m[2],'good');
    }).join('');
}
function pieceIndex(g,ids,p){
    let metal=0,leather=0;
    const fixed={};
    const rows=ids.map((id,i)=>{
        const rec=recipes[id],idx=p.start+i+1;
        metal+=rec.metal_count;leather+=rec.leather_count;
        for(const a of rec.inputs)fixed[a.item]=(fixed[a.item]||0)+a.count;
        return '<a class="piece-link" href="#p'+idx+'">'+icon(id)+'<div><div class="cap">'+pad(i+1)+'　·　'+slots[i]+'</div>'+
               '<b>'+items[id].name+'</b></div><span class="runtime">第 '+pad(folio(idx))+' 页 ›</span></a>';
    }).join('');
    const totals=marksman?['皮革 ×'+leather,...(metal?['金属锭 ×'+metal]:[]),'面料 ×'+ids.length]:
        heavy?['金属锭 ×'+metal,'皮革 ×'+leather,'面料 ×'+ids.length]:
        ['面料 ×'+ids.length,...(metal?['金属锭 ×'+metal]:[]),'皮革 ×'+leather];
    const rest=Object.entries(fixed).map(([id,count])=>items[id].name+' ×'+count);
    const billText=totals.join('　')+(rest.length?(magic||heavy?'<br>':'　')+rest.join('　'):'');
    const right=head('裁缝工作台　·　'+g.name,'套装分件')+
       '<div class="leadline">点击部位，翻阅单件图稿与制作配方</div><div class="list">'+rows+'</div>'+
       '<div class="totals"><h3>全套用料<small>一卷解锁五件　·　逐件裁制</small></h3><p>'+billText+'</p></div>'+foot(p,1);
    return right;
}
function bill(r){
    const cell=(id,text,count)=>'<div class="mat"><div>'+icon(id)+'<b>×'+count+'</b></div><span>'+text+'</span></div>';
    const cloth=cell(fabrics[0].item,'面料',1),metal=r.metal_count?cell(metals[0].item,'金属锭',r.metal_count):'';
    const hide=cell(designs.leather_tiers[0],'皮革',r.leather_count);
    return '<div class="materials">'+(marksman?hide+metal+cloth:heavy?metal+hide+cloth:cloth+metal+hide)+
        r.inputs.map(a=>cell(a.item,items[a.item].name,a.count)).join('')+'</div>';
}
function scales(r){
    const line=(label,panels,cls='')=>'<div class="grades '+cls+'"><label>'+label+'</label>'+
        panels.map(([s,b])=>'<span>'+s+'<b>+'+pct(b)+'</b></span>').join('')+'</div>';
    const hides=designs.leather_tiers;
    const hideWeight=designs.leather_weight??(1-designs.metal_weight-designs.fabric_weight);
    const fabricWeight=1-hideWeight-(r.metal_count?designs.metal_weight:0);
    const cloth=line('面料',fabrics.map(f=>[f.name,f.quality_bonus*fabricWeight]));
    const metal=r.metal_count?line('金属锭',metals.map(m=>[items[m.item].name,m.damage_bonus*designs.metal_weight])):'';
    const hide=line('皮革',hides.map((id,i)=>[items[id].name,.1*hideWeight*i/(hides.length-1)]),'hide');
    return '<div class="scale">'+(marksman?hide+metal+cloth:heavy?metal+hide+cloth:cloth+metal+hide)+'</div>';
}
const labels={moveSpeedPercent:'移动速度',sprintStaminaCost:'奔跑体力消耗',firearmStabilityPercent:'枪械稳定性',critRes:'暴击抵抗',
    firearmRecoilPercent:'枪械后坐力',reloadSpeed:'换弹速度',adsPercent:'瞄准时间',maxHp:'生命上限',maxHpPercent:'生命上限',
    stunResist:'眩晕抵抗',castSpeedPercent:'施法速度',magicCostPercent:'魔法消耗',
    magicAttackPercent:'魔法攻击力',magicCooldownPercent:'法术冷却时间',maxMpPercent:'魔法上限',
    int:'智力',con:'体质',wis:'精神',crit:'暴击率',critDamageBonus:'暴击伤害',bowDrawSpeed:'拉弓速度',meleeAttackSpeed:'近战攻速',
    meleeDamagePercent:'近战伤害',meleeStaminaCost:'近战体力消耗',str:'力量',dex:'敏捷',luck:'幸运',bowNockSpeed:'搭箭速度'};
function statistics(p,v){
    const line=(name,value)=>'<div class="equation"><b>'+name+'</b>'+value+'</div>';
    if(heavy&&p.belt){
        const effect=(label,k)=>line(label,'（'+pct(v.bonusStats[k])+(v.bonusPerEnhance[k]>0?' ＋ ':' − ')+pct(Math.abs(v.bonusPerEnhance[k]))+' × L）× 工艺倍率');
        return '<div class="curve beltcurve">'+effect('近战攻速','meleeAttackSpeed')+effect('近战体力消耗','meleeStaminaCost')+
          '<p>工艺倍率 ＝ 1 ＋ 材质保底 ＋ 裁剪加成</p></div>'+heading('独立图稿','腰带')+
          '<p class="remark">单独学习破阵近战腰带图纸。腰带不计入五件套，强化和工艺会提高近战攻速，降低近战体力消耗。</p>';
    }
    if(magic&&p.belt){
        const effect=(label,k)=>line(label,'（'+pct(v.bonusStats[k])+' − '+pct(-v.bonusPerEnhance[k])+' × L）× 工艺倍率');
        return '<div class="curve beltcurve">'+effect('法术冷却','magicCooldownPercent')+effect('法力消耗','magicCostPercent')+
          '<p>工艺倍率 ＝ 1 ＋ 材质保底 ＋ 裁剪加成</p></div>'+heading('独立图稿','腰带')+
          '<p class="remark">单独学习星律导能腰带图纸。腰带不计入五件套，冷却时间与法力消耗随强化和工艺提升而减少。</p>';
    }
    if(p.belt){
        return '<div class="curve">'+line('换弹速度','（'+pct(v.bonusStats.reloadSpeed)+' ＋ '+pct(v.bonusPerEnhance.reloadSpeed)+' × L）× 工艺倍率')+
          '<p>工艺倍率 ＝ 1 ＋ 材质保底 ＋ 裁剪加成</p></div>'+
          heading('独立图稿','腰带')+'<p class="remark">单独学习这张制作图纸。腰带不计入五件套，裁制品质只提升随强化等级变化的属性。</p>';
    }
    const d=v.defense;
    const curve=(a,b,c)=>a+' ＋ '+b+' × L'+(c?' ＋ '+c+' × L(L−1) ÷ 2':'');
    const stat=line('物防',curve(d.base,d.perEnhance,d.enhanceCurve))+
      (d.magicBase?line('魔防',curve(d.magicBase,d.magicPerEnhance,d.magicEnhanceCurve)):'');
    const effects=Object.entries(v.bonusStats||{}).filter(([,v])=>v).map(([key,value])=>{
        const amount=['maxHp','int','wis','con','str','dex','luck'].includes(key)?String(value):['crit','critRes','stunResist'].includes(key)?value+'%':pct(value);
        const bad=['sprintStaminaCost','adsPercent','firearmRecoilPercent','magicCostPercent','magicCooldownPercent','meleeStaminaCost'].includes(key)?value>0:value<0;
        return label(labels[key]||key,(value>0?'+':'')+amount,bad?'cost':'');
    }).join('');
    if(work){
        const bonus=effects?heading('单件加成','不含套装效果')+'<div class="props">'+effects+'</div>':
            heading('套装加成','单件无额外加成　·　穿齐五件生效')+'<div class="setstats">'+bonuses(p.group.pieces[1])+'</div>';
        return '<div class="curve">'+stat+'<p>工艺倍率 ＝ 1 ＋ 材质保底 ＋ 裁剪加成<br>物防先向下取整，乘工艺倍率后再向下取整</p></div>'+bonus;
    }
    return '<div class="curve">'+stat+'<p>防御先向下取整，乘工艺倍率后再向下取整</p></div>'+
      heading('单件加成','不含套装效果')+(effects?'<div class="props">'+effects+'</div>':'<p class="remark">此件无额外属性。集齐并穿戴五个部位后，获得套装总览中列出的加成。</p>');
}
function detail(p){
    const id=p.id,r=recipes[id],v={...items[id],...combat[id]};
    const tabs=p.belt?'<div class="statbar">独立图纸　·　单独收录</div>':
      '<div class="tabs">'+slots.map((s,j)=>'<a href="#p'+(p.start+j+1)+'" class="'+(p.part===j?'current':'')+'">'+s+'</a>').join('')+'</div>';
    const sub=p.belt?'独立图稿 '+pad(p.order)+'　·　腰带':p.group.name+'　·　'+pad(p.part+1)+' / 05';
    const left=title(v.name,sub)+'<div class="bigart '+(p.belt?'beltart':'')+'">'+axes()+icon(id)+'</div>'+tabs+
       '<div class="introbox"><h3>'+seal+'基础介绍</h3><p>'+copy[id]+'</p></div>'+foot(p,0);
    const right=head('图稿详录　·　'+v.name,'概览')+'<div class="facts"><div>装备部位<b>'+(p.belt?'腰带':slots[p.part])+
       '</b></div><div>制作地点<b>裁缝工作台</b></div></div>'+
       heading('制作用料','同类材料选用同一种')+bill(r)+heading('材质保底',(r.metal_count?'三':'两')+'项合计 ≤ 10%　·　裁剪另加 ≤ 15%')+scales(r)+
       heading('基本属性','L 为强化等级')+statistics(p,v)+foot(p,1);
    return leaf('left',left)+leaf('right',right);
}
function render(p){
    return '<main class="spread tac '+bookName.toLowerCase()+'" id="p'+p.idx+'" style="--accent:'+(p.belt?(heavy?'#803e28':magic?'#493879':'#48443a'):copy[p.group.id].ink)+'">'+
        deco.engraving()+(p.part===undefined&&!p.belt?overview(p):detail(p))+'</main>';
}
function html(style,content){
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>设计图册 · '+family+'防具</title><style>'+style+'</style><body>'+content+'</body></html>';
}
async function ready(page,file){
    await page.goto(url(file));
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(img=>img.decode()));});
}
async function main(){
    const out=path.join(src,'Spreads');fs.mkdirSync(out,{recursive:true});fs.mkdirSync(review,{recursive:true});
    const book=path.join(src,bookName+'.html');
    const proofsOnly=process.argv.includes('--proofs-only');
    const selected=process.argv.find(v=>v.startsWith('--production-set='))?.split('=')[1];
    const run=selected?pages.filter(p=>p.group?.id===selected):pages;
    if(selected&&(proofsOnly||run.length!==6))throw Error('Expected one complete production set');
    if(!proofsOnly)fs.writeFileSync(book,html(css,run.map(render).join('')));
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--no-first-run','--disable-background-networking']});
    try{
        if(proofsOnly){
            const plates=JSON.parse(read(src,'plates.json'));
            await require('./proofs.cjs')({browser,plates,pages,collections,src,review,html,url,files,ready,pad,bookName,family});
            return;
        }
        const page=await browser.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
        await ready(page,book);
        const plates=[];
        for(const p of run){
            const name='T_Workshop_'+p.id,proof=pad(p.idx+1)+'_'+p.id.replace(/^ue_/,'')+'.jpg';
            const node=page.locator('#p'+p.idx);
            await node.screenshot({path:path.join(out,name+'.png')});
            if(selected){
                plates.push({name,output:p.id,title:p.name});
                console.log('PRINT',name);
                continue;
            }
            await node.evaluate(el=>el.classList.add('proof'));
            await node.screenshot({path:path.join(review,proof),type:'jpeg',scale:'css',quality:96});
            plates.push({name,output:p.id,proof,title:p.name});
            console.log('PRINT',name);
        }
        fs.writeFileSync(path.join(src,'plates.json'),JSON.stringify(plates,null,2));
        if(selected)return;
        await page.pdf({path:path.join(review,bookName+'Folio.pdf'),printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false});
        await require('./proofs.cjs')({browser,plates,pages,collections,src,review,html,url,files,ready,pad,bookName,family});
    }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
