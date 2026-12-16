/* The first two samples stay at pages 03/05. The in-game index draws newly learned entries into rows 3–5. */
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const deco=require('./ornaments.cjs');
const root=path.resolve(__dirname,'../../../../..');
const [source,review,edge]=process.argv.slice(2);
const art=path.join(path.dirname(source),'20261212-Pages','Art');
const read=p=>fs.readFileSync(p,'utf8').replace(/^\uFEFF/,'');
const readTable=name=>JSON.parse(read(path.join(root,'Content','ColdSteelData',name+'.json')));
const items=readTable('items'),formulas=readTable('combat-weapon-formulas');
const workshop=readTable('melee-gunsmith');
const recipes=readTable('forging-recipes').recipes;
const plan=JSON.parse(read(path.join(__dirname,'../pages.json')));
const url=(...p)=>pathToFileURL(path.join(...p)).href;
const fontdir=path.join(root,'Content/UI/CookingManual/Fonts');
// Use each approved inventory cutout, with its original aspect ratio and alpha.
// The crystal sword is a generated-icon catalog entry with a shipped same-ID PNG.
const picture=(key,style,size)=>{
    const relative=items[key].ue_icon || 'Icons/'+key+'.png';
    const png=url(root,'Content/ColdSteelData',relative);
    return '<div class="art '+style+' '+size+'"><img src="'+png+'" alt="'+items[key].name+'"></div>';
};
const pad=n=>String(n).padStart(2,'0');
const sep=deco.separator();
const head=(small,title)=>'<div class="headrow"><div><div class="eyebrow">'+small+'</div><h1>'+title+'</h1></div>'+deco.compass()+'</div>'+sep;
const rule=(title,more='')=>'<h2 class="heading"><svg viewBox="0 0 120 120">'+deco.rosette(60,60,118)+'</svg>'+title+(more?'<span class="sidenote">'+more+'</span>':'')+'</h2>';
const pair=(label,value,cl='')=>'<div class="pair"><span class="key">'+label+'</span><span class="val '+cl+'">'+value+'</span></div>';
const trait=(title,copy)=>'<section class="trait"><strong>'+title+'</strong><p>'+copy+'</p></section>';
const footer=(k,n)=>'<footer><span>设计图册　·　'+k+'</span><span>'+pad(n)+'</span></footer>';
const blurb=copy=>'<div class="blurb"><h3>基础介绍</h3><p>'+copy+'</p></div>';
const glyphs={str:'力量',dex:'敏捷',int:'智力',intt:'智力',wis:'精神'};
// Match CoreCombatFormula::Weapon before quality, item effects and player-specific modifiers.
// Each line is one additive term. The final round applies to the whole expression.
function damageExpression(formula) {
    const number=n=>String(Number(n.toFixed(6)));
    const level='<em>L</em>';
    const growth=(base,perLevel)=>number(base)+(perLevel?' ＋ '+number(perLevel)+' × '+level:'');
    const terms=[growth(formula.base,formula.enhanceFlat)];
    for (const attr of formula.attrs) {
        if(!attr.base&&!attr.perEnhance)continue;
        const factor=growth(attr.base,attr.perEnhance);
        terms.push(glyphs[attr.key]+' × '+(attr.perEnhance?'（'+factor+'）':factor));
    }
    return '<div class="formula"><div class="formulaTitle"><strong>伤害公式</strong>'+
        '<span>'+level+' 为强化等级</span></div><div class="terms">'+
        terms.map((text,i)=>'<div><i>'+(i?'＋':'')+'</i><b>'+text+'</b></div>').join('')+
        '</div><div class="rounding">各项相加后四舍五入</div></div>';
}
const intro='<section class="leaf home"><div class="eyebrow">林溪镇工坊藏本　·　手绘图稿</div><h1>设计图册</h1>'+
    '<div class="sub">装备与武器</div>'+sep+'<img class="crest" src="'+url(art,'Crest.png')+'">'+
    '<p class="personal">旧稿上还留着炉火的烟味。<br>每得一张新图，便在这里添上一页。</p>'+
    '<div class="note guide"><h3>翻阅指引</h3><p>点击右侧目录中的名称，直达对应图稿。</p>'+
    '<p>点击左右书页，或用滚轮、方向键翻页。</p><p>右键使用灰白绳图纸，学会配方并收录图稿。</p>'+
    '<p>右键或按 Esc 合上图册。</p></div>'+footer('卷首',1)+'</section>';
const watermark='<svg class="watermark" viewBox="0 0 480 480">'+deco.rosette(240,240,421)+'</svg>';
function entry(index,title,thumb,meta,status) {
    return '<a class="entry" href="#s'+(index+1)+'"><div class="thumb">'+thumb+
        '</div><div class="entryMain"><div class="titleline"><small>'+pad(index+1)+'</small><span>'+title+
        '</span><b>第 '+pad(index*2+3)+' 页 ▸</b></div><p>'+meta+'</p><p class="status">'+status+'</p></div></a>';
}
function drafting() {
    let ticks='';
    for(let i=0;i<72;i++) ticks+='<path d="M0 -220v'+(i%6?6:14)+'" transform="rotate('+i*5+')"/>';
    return '<svg class="axes" width="580" height="620" viewBox="-290 -310 580 620" fill="none" stroke="#956c38" stroke-width="1.35">'+
        '<circle r="221"/><circle r="208" stroke-dasharray="3 9"/><path d="M-257 0H257M0 -255V255" stroke-dasharray="24 8 4 8"/>'+
        '<path d="M-183 -183l366 366M-183 183l366 -366" stroke-dasharray="2 9"/>'+ticks+
        deco.star(-254,0,15)+deco.star(254,0,15)+'</svg>';
}
function record(page,i) {
    const key=page.def,item=items[key],f=formulas[key],recipe=recipes.find(r=>r.id===page.recipe&&r.output===key);
    const words=workshop.weapons.find(w=>w.id===key);
    const costs=recipe.inputs.map(v=>[items[v.item].name,v.count]);
    costs.push(['同种金属锭',recipe.metal_count]);
    const bill=costs.map(([k,n])=>k+'<em>×'+n+'</em>').join('<i>·</i>');
    const number=3+2*i;
    const type=item.weaponTypeTag || item.type;
    let details='';
    if(!words.traits.length){
        details=trait('无固有特效','基础伤害随力量、敏捷与强化等级提高。');
    } else if(item.innate_erosion_intelligence && item.innate_erosion_wisdom) {
        const n=a=>Math.round(a*100)+'%';
        details=trait('天生侵蚀','附加魔法伤害＝智力×'+n(item.innate_erosion_intelligence)+'＋精神×'+n(item.innate_erosion_wisdom)+
            '。<br>这部分伤害随连击与重击倍率提高。');
    }
    const text=page.style==='steel'?'银灰色剑身修长，向尖端渐收。<br>深褐皮革包覆长柄，柄尾嵌一枚钢制圆首。':
        '魔力凝成冰蓝晶体，紫色铭纹贯穿剑身。<br>金色的星光映在晶面上，像冰层里的微火。';
    const left='<section class="leaf intro"><div class="eyebrow">工坊图稿　·　第 '+pad(i+1)+' 号</div><h1>'+item.name+
        '</h1><div class="submeta">'+type+'　·　'+page.caption+'</div>'+sep+
        '<div class="drawing">'+drafting()+picture(key,page.style,'large')+'</div>'+blurb(text)+footer(type,number)+'</section>';
    const right='<section class="leaf right spec">'+head('图稿详录　·　'+item.name,'概览')+
        '<div class="overview">'+pair('装备类型',type)+
        pair('锻造用料',bill,'materials')+'</div>'+rule('基本属性','原装')+
        damageExpression(f)+pair('基础攻击间隔',item.attack_seconds+' 秒')+
        pair('基础攻击距离',item.melee_reach_cm+' cm')+rule('特性')+
        '<div class="passives">'+details+'</div>'+footer('属性与特性',number+1)+'</section>';
    return {html:left+right,entry:entry(i,item.name,picture(key,page.style,'mini'),type+'　·　'+page.caption,i===0?'自带图稿　·　制作需学习':'已学习　·　锻造工作台')};
}
const rows=plan.map(record);
const opening=(count,steelLearned)=>intro+'<section class="leaf right"><div class="tocHead">'+head('卷首索引　·　点击名称直达图页','图稿总目')+'</div>'+
   watermark+rows.slice(0,count).map(r=>steelLearned?r.entry.replace('自带图稿　·　制作需学习','已学习　·　锻造工作台'):r.entry).join('')+footer('目录',2)+'</section>';
const empty='<section class="leaf intro"></section><section class="leaf right spec">'+head('工坊藏稿　·　新收录','概览')+'</section>';
const tile=(name)=>'<div class="tile"><img src="'+name+'"></div>';
const tiles='<div id="tiles" class="strip">'+[url(root,'Content/ColdSteelData/Icons/WovenScroll/mod_blueprint_special.png'),
    url(root,'Content/ColdSteelData/Icons/WovenScroll/mod_blueprint_legendary.png'),url(art,'Crest.png'),
    url(root,'Content/ColdSteelData/Icons/engineering_materials.png')].map(tile).join('')+'</div>';
async function main() {
    const options={paper:url(path.dirname(source),'20261212-Engraved','Art/Vellum.png'),regular:url(fontdir,'LXGWWenKai-Regular.ttf'),
        medium:url(fontdir,'LXGWWenKai-Medium.ttf')};
    const css=read(path.join(__dirname,'layout.css')).replace(/%%(\w+)%%/g,(_,k)=>options[k]);
    const learning=process.argv.includes('--learning');
    const spreads=learning?[['Start',opening(1,false)],['SteelKnown',opening(1,true)],['CrystalKnown',opening(2,false)],['BothKnown',opening(2,true)]]:
        [['Index',opening(2,false)],['Steel',rows[0].html],['Crystal',rows[1].html]];
    const includeSupplements=process.argv.includes('--supplements');
    if(includeSupplements)spreads.push(['Supplement',empty]);
    const frame=deco.engraving();
    const html='<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><title>设计图册 · 工坊图稿</title><style>'+css+'</style><body>'+
        spreads.map(([k,h],i)=>'<main class="spread" id="s'+i+'">'+frame+h+'</main>').join('')+tiles+'</body></html>';
    fs.mkdirSync(review,{recursive:true});
    const print=path.join(source,'Spreads');
    fs.mkdirSync(print,{recursive:true});
    const file=path.join(review,'DesignFolio.html');
    fs.writeFileSync(file,html);
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--disable-background-networking','--no-first-run']});
    try{
        const page=await browser.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
        await page.goto(pathToFileURL(file).href);
        await page.evaluate(()=>document.fonts.ready);
        for (const [i,[token]] of spreads.entries()){
            const spread=page.locator('#s'+i);
            const dest=path.join(print,'T_Workshop_'+token+'.png');
            await spread.screenshot({path:dest});
            if(i<3){
                fs.copyFileSync(dest,path.join(review,token+'.png'));
                await spread.screenshot({path:path.join(review,token+'.jpg'),type:'jpeg',quality:93,scale:'css'});
            }
            console.log('Bound spread '+token);
        }
        if(includeSupplements)await page.locator('#tiles').screenshot({path:path.join(print,'T_Workshop_Marks.png'),scale:'css',omitBackground:true});
        if(learning){
            const plans=JSON.parse(read(path.join(source,'plans.json')));
            const cells=Object.values(plans).sort((a,b)=>a.craft_plate-b.craft_plate).map(r=>
                '<div><img src="'+url(root,'Content/ColdSteelData',r.craft_icon)+'"></div>').join('');
            const sheet=path.join(review,'EquipmentPlates.html');
            fs.writeFileSync(sheet,'<meta charset="utf-8"><style>body{margin:0;display:grid;grid-template-columns:repeat(12,320px);width:3840px;height:3200px}div{display:grid;place-items:center;width:320px;height:320px}img{width:312px;height:312px;object-fit:contain}</style>'+cells);
            await page.goto(pathToFileURL(sheet).href);
            await page.screenshot({path:path.join(print,'T_Workshop_Equipment.png'),fullPage:true,omitBackground:true,scale:'css'});
        }
    }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
