/* Offline UI authoring, using the same project fonts, stock and engravings as the first two leaves.
 * node print.cjs <source-dir> <review-dir> <Edge executable> [--machine-guns|--snipers|--shotguns|--pistols|--bows|--two-handed|--one-handed|--shields|--staffs]
 * The live page number and back link are drawn by the reader, never baked into the UE texture.
 */
const path=require('node:path'), fs=require('node:fs'), {pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const deco=require('../Engraved/ornaments.cjs');
const [src,review,edge]=process.argv.slice(2);
const root=path.resolve(__dirname,'../../../../..');
const data=path.join(root,'Content/ColdSteelData');
const read=(...a)=>fs.readFileSync(path.join(...a),'utf8').replace(/^\uFEFF/,'');
const url=(...a)=>pathToFileURL(path.join(...a)).href;
const table=file=>JSON.parse(read(data,file+'.json'));
const mg=process.argv.includes('--machine-guns');
const sniper=process.argv.includes('--snipers');
const shotgun=process.argv.includes('--shotguns');
const pistol=process.argv.includes('--pistols');
const bow=process.argv.includes('--bows');
const two=process.argv.includes('--two-handed');
const one=process.argv.includes('--one-handed');
const forge=one||two;
const shield=process.argv.includes('--shields');
const staff=process.argv.includes('--staffs');
const series=staff?'Staffs':shield?'Shields':one?'OneHanded':two?'TwoHanded':bow?'Bows':pistol?'Pistols':shotgun?'Shotguns':sniper?'Snipers':mg?'MachineGuns':'Rifles';
const titleOfSeries=staff?'法杖':shield?'盾牌':one?'单手武器':two?'双手武器':bow?'弓':pistol?'手枪':shotgun?'散弹枪':sniper?'狙击枪':mg?'机枪':'自动步枪';
const startFolio=5+(mg && process.argv.includes('--volume-two') ? 2*JSON.parse(read(__dirname,'pages.json')).length : 0);
const sheets=JSON.parse(read(__dirname,'..',series,'pages.json'));
const out=path.join(src,'Spreads');
const items=table('items');
if(bow)Object.assign(items,table('bows'));
const prepared=sniper && fs.existsSync(path.join(src,'prepared.json'))?JSON.parse(read(src,'prepared.json')):null;
const assembly=forge||shield||staff?[]:prepared?prepared.recipes:table(bow?'woodworking-recipes':'gun-assembly').recipes;
if(prepared)items[prepared.plan.id]=prepared.plan;
const formulas=shield||staff?{}:table('combat-weapon-formulas'), catalogue=forge||shield||staff?[]:table(bow?'bow-gunsmith':'gunsmith').weapons;
const fonts=path.join(root,'Content/UI/CookingManual/Fonts');
const files={paper:url(path.dirname(src),'20261212-Engraved','Art','Vellum.png'),
  regular:url(fonts,'LXGWWenKai-Regular.ttf'),medium:url(fonts,'LXGWWenKai-Medium.ttf')};
const css=read(__dirname,'../Engraved/layout.css').replace(/%%(\w+)%%/g,(_,k)=>files[k])+read(__dirname,'rifles.css')+
    (forge?read(__dirname,'../TwoHanded/pages.css'):shield||staff?read(__dirname,'..',series,'pages.css'):'');
const pad=n=>String(n).padStart(2,'0');
const rune='<svg viewBox="0 0 120 120">'+deco.rosette(60,60,118)+'</svg>';
const heading=(s,tag='')=>'<h2 class="heading">'+rune+s+(tag?'<span class="sidenote">'+tag+'</span>':'')+'</h2>';
const icon=id=>url(data,items[id].ue_icon);
const names={int:'智力',wis:'精神',dex:'敏捷',str:'力量',con:'体质',luck:'幸运'};
const title=s=>'<div class="headrow"><div><div class="eyebrow">图稿详录　·　'+s+'</div><h1>概览</h1></div>'+deco.compass()+'</div>'+deco.separator();
const footer=(word,page,link)=>'<footer><span>设计图册　·　'+word+'</span></footer>'+
   (link?'<span class="liveBack">‹ 返回分目</span>':'')+'<b class="liveNumber">'+pad(page)+'</b>';
const pair=(a,b,c,d,kind='')=>'<div class="summary '+kind+'"><div>'+a+'<b>'+b+'</b></div><i class="break"></i><div>'+c+'<b>'+d+'</b></div></div>';
function seal(){
    let tick='';
    for(let i=0;i<96;++i)tick+='<path transform="rotate('+i*3.75+')" d="M0 -235v'+(i%8?i%2?5:8:16)+'"/>';
    return '<svg class="axes" viewBox="-315 -302 630 604" fill="none" stroke="#916536" stroke-width="1.35">'+
      '<g opacity=".69"><circle r="236"/><circle r="242"/><circle r="198" stroke-dasharray="7 6"/>'+tick+
      '<path stroke-dasharray="32 8 4 8" d="M0 -278V278 M-315 0H315M-174 -174L174 174M-174 174L174 -174"/>'+
      '<path d="M-260 -55V-183H-137M260 -55V-183H137M-260 55V183H-137M260 55V183H137"/>'+
      '<path d="M-252 -141V-175H-218M252 -141V-175H218M-252 141V175H-218M252 141V175H218" stroke="#274d57" stroke-width="2"/>'+
      '</g>'+deco.star(0,-243,23)+deco.star(0,243,23)+
      [[-260,-183],[-260,183],[260,-183],[260,183]].map(([x,y])=>deco.star(x,y,10)).join('')+'</svg>';
}
function costs(r){
    const material=(id,count,name=items[id].name)=>'<div class="material"><img src="'+icon(id)+'"><span>'+name+'</span><b>× '+count+'</b></div>';
    const metals=table('forging-recipes').metals;
    if(bow){
        const wood=table('wood-cores');
        const metal=r.metal_count>0;
        const opts=metal?metals:wood.cores;
        const label=metal?'金属锭':'木芯';
        const types=opts.map(m=>items[m.item].name.replace(metal?/锭$/:/芯$/,'')).join('、');
        const extra=material(opts[0].item,metal?r.metal_count:wood.core_count,label);
        const fixed=r.inputs.map(v=>material(v.item,v.count)).join('');
        return '<div class="bill"><h3>制作用料<small>'+label+'任选一种</small></h3>'+
          '<div class="bill-grid'+(metal?' duo':'')+'">'+(metal?extra+fixed:fixed+extra)+'</div>'+
          '<div class="options">'+types+'</div></div>';
    }
    const choices=metals.map(m=>items[m.item].name.replace(/锭$/,'')).join('、');
    const grid=r.inputs.length===2 ? 'bill-grid trio':'bill-grid';
    return '<div class="bill"><h3>制作用料<small>金属锭任选一种　'+choices+'</small></h3><div class="'+grid+'">'+
        material(metals[0].item,r.metal_count,'金属锭')+
        r.inputs.map(v=>material(v.item,v.count)).join('')+'</div></div>';
}
function formula(f) {
    const add=(v,l)=>String(v)+(l?' ＋ '+l+' × <em>L</em>':'');
    const parts=[add(f.base,f.enhanceFlat),...f.attrs.map(a=>names[a.key]+' ×（'+add(a.base,a.perEnhance)+'）')];
    const caption=shotgun?'整发伤害公式':'伤害公式';
    return '<div class="formula"><div class="formulaTitle"><strong>'+caption+'</strong><span><em>L</em> 为强化等级</span></div>'+
      '<div class="terms">'+parts.map((s,i)=>'<div><i>'+(i?'＋':'')+'</i><b>'+s+'</b></div>').join('')+
      '</div><div class="rounding">各项相加后四舍五入</div></div>';
}
function spread(page,i) {
    const key=page.id, item=items[key], r=assembly.find(x=>(bow?x.output.item:x.output)===key);
    const plan=items['craft_plan_'+r.id.toLowerCase()];
    if(plan.craft_output!==key)throw Error('Unbound entry '+key);
    const model=catalogue.find(x=>x.id===key);
    const stats=model.base;
    const percent=n=>Math.round(n*100)+'%';
    const description=sniper?'暴击伤害+'+percent(item.critDamageBonus):
        pistol?page.description.replace('{weak}',()=>percent(item.innate_weakpoint_percent))
            .replace('{armor}',()=>percent(item.innate_armor_penetration)):
        shotgun?page.description.replace('{growth}',String(formulas[key].enhanceFlat)):
        mg?model.traits.find(t=>t.icon==='drawback').text.replace('；','，'):page.description;
    const category=mg||sniper||pistol?item.weaponTypeTag:titleOfSeries;
    const metrics=bow?pair(r.metal_count?'金属锭保底':'木芯保底','0～10%','加工加成','0～15%','metrics'):
        pair('基础攻击间隔',Math.round(stats.fire_interval*1000)+' 毫秒','弹匣容量',stats.mag_size+' 发','metrics');
    const traits=bow?'<section class="trait"><strong>'+model.traits.find(t=>/^(腰射散布|原厂有效射程|拉弓速度)/.test(t.text)).text+
        '</strong><p>暴击伤害+'+percent(item.critDamageBonus)+'　·　仅弱点暴击　·　无声射击</p></section>':
        '<section class="trait"><strong>'+(sniper?'原装加成':page.trait)+'</strong><p>'+description+'</p></section>';
    const left='<section class="leaf intro"><div class="lead"><div class="eyebrow">卷二　·　远程武器</div>'+
       '<h1>'+item.name+'</h1><div class="submeta">'+titleOfSeries+'　·　图稿 '+pad(i+1)+'</div></div>'+
       deco.separator()+'<div class="drawing">'+seal()+'<img src="'+icon(key)+'"></div>'+
       '<div class="blurb"><h3>'+rune+'基础介绍</h3><p>'+page.intro+'</p></div>'+footer(titleOfSeries,startFolio+i*2,true)+'</section>';
    const right='<section class="leaf right spec">'+title(item.name)+
        pair('装备类型',category,'制作地点',plan.craft_station)+costs(r)+
        heading('基本属性','原装')+formula(formulas[key])+
        metrics+heading('特性')+traits+
        footer('属性与特性',startFolio+1+i*2,false)+'</section>';
    return '<main class="spread rifle'+(bow?' bow':pistol?' pistol':shotgun?' shotgun':'')+'" id="s'+i+'">'+deco.engraving()+left+right+'</main>';
}
async function ready(page,file) {
    await page.goto(url(file));
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,x=>x.decode()))});
}
async function main() {
    fs.mkdirSync(out,{recursive:true});
    fs.mkdirSync(review,{recursive:true});
    const html=path.join(src,series+'.html');
    const template=forge?'../TwoHanded/spread.cjs':staff?'../Staffs/spread.cjs':shield?'../Shields/spread.cjs':null;
    const edition=template?require(template)({items,table,formulas,url,data,seal,deco,pad,heading,title,footer,pair,rune,formula,series,titleOfSeries}):null;
    const layouts=sheets.map(edition?edition.spread:spread).join('');
    fs.writeFileSync(html,'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>设计图册 · '+titleOfSeries+'</title>'+
       '<style>'+css+'</style><body>'+layouts+'</body></html>');
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--no-first-run','--disable-background-networking']});
    try {
        const page=await browser.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
        await ready(page,html);
        const plates=[];
        for (const [i,p] of sheets.entries()){
            const slot=page.locator('#s'+i);
            const name='T_Workshop_'+p.id;
            const filename=pad(i+1)+'_'+p.id.replace(/^ue_/,'')+'.jpg';
            await slot.screenshot({path:path.join(out,name+'.png')});
            await slot.evaluate(n=>n.classList.add('proof'));
            await slot.screenshot({path:path.join(review,filename),type:'jpeg',quality:95,scale:'css'});
            plates.push({name,output:p.id,proof:filename});
            console.log('FOLIO_PAGE',name,filename);
        }
        const packages=edition?.icons?[...plates,await edition.icons(browser,src,out,sheets,ready)]:plates;
        fs.writeFileSync(path.join(src,'plates.json'),JSON.stringify(packages,null,2));
        if((staff||shield)&&plates.length===1){
            fs.copyFileSync(path.join(review,plates[0].proof),path.join(review,'Overview.jpg'));
            return;
        }
        const overview=path.join(review,series+'.html');
        const cards=plates.map((p,i)=>'<figure><img src="'+p.proof+'"><figcaption>'+pad(i+1)+'　'+items[p.output].name+'</figcaption></figure>');
        const count={3:'三',5:'五',7:'七',10:'十'}[sheets.length]||sheets.length;
        const cover='<header><div>林溪镇工坊藏本</div>'+deco.separator()+'<h1>设计图册</h1><h2>'+(staff?'卷三':forge||shield?'卷一':'卷二')+'　·　'+titleOfSeries+'</h2>'+deco.compass()+'<p>全'+count+'稿　／　图版合览</p></header>';
        const gridCSS='@font-face{font-family:wen;src:url("'+files.medium+'")}*{box-sizing:border-box;margin:0}body{background:#13252a;padding:36px;display:grid;grid-template-columns:1fr 1fr;gap:26px;font-family:wen;color:#ecd8ad}figure{position:relative}img{display:block;width:100%}header{display:flex;flex-direction:column;align-items:center;justify-content:center;border:2px solid #c99954;outline:1px solid #a17948;outline-offset:-10px;font-size:27px;letter-spacing:5px}header svg{width:136px;height:136px;margin:28px auto}header .fillet{width:64%;height:auto;margin:24px auto}h1{font-size:82px;letter-spacing:18px;color:#f5e8c9}h2{margin-top:12px;font-size:38px;color:#d3aa67}header p{font-size:24px}figcaption{position:absolute;bottom:0;left:50%;transform:translateX(-50%);background:#1a343bf5;padding:5px 18px;font-size:22px;letter-spacing:1px}';
        const band=two?'header{grid-column:span 2;flex-direction:row;gap:42px;padding:20px}header svg{order:-1;width:110px;height:110px;margin:0}header .fillet{display:none}h1{font-size:58px}h2{margin:0}':'';
        fs.writeFileSync(overview,'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>'+gridCSS+band+'</style><body>'+cover+cards.join('')+'</body></html>');
        const grid=await browser.newPage({viewport:{width:2048,height:1400}});
        await ready(grid,overview);
        await grid.screenshot({path:path.join(review,'Overview.jpg'),fullPage:true,type:'jpeg',quality:94});
    } finally {await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
