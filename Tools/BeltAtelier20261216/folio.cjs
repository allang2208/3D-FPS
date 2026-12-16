// Refresh only the bound tactical belt illustration in the previous printed master.
const path=require('node:path'), fs=require('node:fs');
const {pathToFileURL}=require('node:url'),{chromium}=require('playwright');
const root=process.argv[2], key='ue_tactical_magazine_belt';
const master=path.join(root,'../SourceAssets/Items/EquipmentBlueprint/20261216-Tactical');
const plates=JSON.parse(fs.readFileSync(path.join(master,'plates.json'),'utf8'));
const index=plates.findIndex(p=>p.output===key);
if(index<0)throw Error('No belt plate');
const url=p=>pathToFileURL(p).href;
(async()=>{
    const host=await chromium.launch({executablePath:process.argv[3],headless:true,
        args:['--disable-gpu','--no-first-run','--disable-background-networking']});
    try{
        const page=await host.newPage({viewport:{width:2048,height:1536},deviceScaleFactor:1.5});
        await page.goto(url(path.join(master,'Tactical.html')));
        const spread=page.locator('#p'+index);
        await spread.locator('.beltart img').evaluate((n,src)=>{n.src=src},url(path.join(root,'Icons',key,key+'.png')));
        await spread.evaluate(async el=>{await document.fonts.ready;await Promise.all([...el.querySelectorAll('img')].map(n=>n.decode()));});
        await spread.screenshot({path:path.join(root,plates[index].name+'.png')});
    }finally{await host.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
