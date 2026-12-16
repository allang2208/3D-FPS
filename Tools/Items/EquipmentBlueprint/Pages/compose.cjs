/* Typeset the two folios on the original 3K Cooking Manual paper, at the same layout scale. */
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../../../..');
const [source,review,edge]=process.argv.slice(2);
const read=p=>fs.readFileSync(p,'utf8').replace(/^\uFEFF/,'');
const data=name=>JSON.parse(read(path.join(root,'Content','ColdSteelData',name+'.json')));
const items=data('items'),formulas=data('forging-recipes').recipes;
const plan=JSON.parse(read(path.join(__dirname,'pages.json')));
const sourceDir=path.resolve(source);
const url=(...p)=>pathToFileURL(path.join(...p)).href;
const art=url(sourceDir,'Art','Sword.png');
const fonts=path.join(root,'Content/UI/CookingManual/Fonts');
const paper=path.resolve(sourceDir,'../../../../CookingManual20261208/Textures/T_CookingManual_Paper.png');
const picture=(style,d)=>'<div class="art '+style+' '+d+'"><img src="'+art+'"></div>';
const rule='<div class="rule"><b></b></div>';
const underline='<svg width="183" height="33" viewBox="0 0 183 33"><path d="M 2 4 Q 46 1 99 4 L 125 4 L 175 27" stroke="#92633b" fill="none" stroke-width="1.8"/><circle cx="175" cy="27" r="3.8" fill="#90572a"/></svg>';
function compose(item,n) {
    const r=formulas.find(x=>x.id===item.recipe && x.output===item.def);
    const costs=r.inputs.map(x=>[items[x.item].name,x.count]);
    costs.push(['同种金属锭',r.metal_count]);
    const list=costs.map(([name,num])=>'<span>'+name+'<b>×'+num+'</b></span>').join('');
    const title=items[item.def].name,number='0'+(n+3);
    const toc='<a class="entry" href="#records">'+picture(item.style,'mini')+
        '<div class="labels"><h3>'+title+'</h3><p>'+item.caption+'</p></div>'+
        '<div class="dots"></div><div class="num">'+number+'</div></a>';
    const record='<section class="page item '+item.style+(n?' right':'')+'">'+
        '<div class="kicker">双手剑　·　图'+item.mark+'</div><h1>'+title+'</h1>'+rule+
        '<div class="painting">'+picture(item.style,'large')+'<div class="cap upper">'+item.upper+underline+
        '</div><div class="cap lower">'+item.lower+underline+'</div></div>'+
        '<div class="material"><h2>用料</h2><div class="mats">'+list+'</div></div>'+
        '<div class="note"><i>画稿旁记</i>　<span class="dot">◆</span><br>'+item.notes.join('<br>')+'</div>'+
        '<footer><span>设计图册　·　双手剑</span><em>'+number+'</em></footer></section>';
    return {toc,record};
}
async function main(){
    const content=plan.map(compose);
    const substitutions={paper:url(paper),regular:url(fonts,'LXGWWenKai-Regular.ttf'),
        medium:url(fonts,'LXGWWenKai-Medium.ttf'),crest:url(sourceDir,'Art','Crest.png'),
        entries:content.map(r=>r.toc).join(''),records:content.map(r=>r.record).join('')};
    let markup=read(path.join(__dirname,'folio.html')).replace(/%%(\w+)%%/g,(_,k)=>substitutions[k]);
    fs.mkdirSync(review,{recursive:true});
    fs.mkdirSync(path.join(sourceDir,'Spreads'),{recursive:true});
    const html=path.join(review,'DesignFolio.html');
    fs.writeFileSync(html,markup);
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--disable-background-networking','--no-first-run']});
    try {
        const page=await browser.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
        await page.goto(pathToFileURL(html).href);
        await page.evaluate(()=>document.fonts.ready);
        for (const [id,name] of [['opening','01_Title_Contents'],['records','02_Steel_Crystal']]){
            await page.locator('#'+id).screenshot({path:path.join(review,name+'.png')});
            fs.copyFileSync(path.join(review,name+'.png'),path.join(sourceDir,'Spreads',id==='opening'?'T_DesignFolio_Title.png':'T_DesignFolio_Twins.png'));
            await page.locator('#'+id).screenshot({path:path.join(review,name+'.jpg'),type:'jpeg',quality:91,scale:'css'});
            const rect=await page.locator('#'+id).boundingBox();
            const leaves=id==='opening'?['01_Title','02_Contents']:['03_Steel','04_Crystal'];
            for (const [i,leaf] of leaves.entries()){
                await page.screenshot({path:path.join(review,leaf+'.png'),fullPage:true,
                    clip:{x:rect.x+1024*i,y:rect.y,width:1024,height:1536}});
            }
            console.log('Spread',name);
        }
    } finally {await browser.close();}
}
main().catch(e=>{console.error(e); process.exitCode=1});
