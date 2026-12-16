/* Full spreads in a single zoomable PDF. No change to the unnumbered game plates. */
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const [src,review,edge]=process.argv.slice(2);
const mg=process.argv.includes('--machine-guns');
const sniper=process.argv.includes('--snipers');
const shotgun=process.argv.includes('--shotguns');
const pistol=process.argv.includes('--pistols');
const bow=process.argv.includes('--bows');
const two=process.argv.includes('--two-handed');
const one=process.argv.includes('--one-handed');
const shield=process.argv.includes('--shields');
const staff=process.argv.includes('--staffs');
const series=staff?'Staffs':shield?'Shields':one?'OneHanded':two?'TwoHanded':bow?'Bows':pistol?'Pistols':shotgun?'Shotguns':sniper?'Snipers':mg?'MachineGuns':'Rifles';
const pdf=staff?'StaffFolio.pdf':shield?'ShieldFolio.pdf':one?'OneHandedFolio.pdf':two?'TwoHandedFolio.pdf':bow?'BowFolio.pdf':pistol?'PistolFolio.pdf':shotgun?'ShotgunFolio.pdf':sniper?'SniperFolio.pdf':mg?'MachineGunFolio.pdf':'RifleFolio.pdf';
(async()=>{
    const browser=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--no-first-run','--disable-background-networking']});
    try {
        const page=await browser.newPage({viewport:{width:2048,height:1536}});
        await page.goto(pathToFileURL(path.join(src,series+'.html')).href);
        await page.addStyleTag({content:'@page{size:2048px 1536px;margin:0}html,body{margin:0;padding:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}main.spread{break-inside:avoid;break-after:page}main.spread:last-child{break-after:auto}'});
        await page.evaluate(async()=>{
            document.querySelectorAll('main').forEach(el=>el.classList.add('proof'));
            await document.fonts.ready;
            await Promise.all(Array.from(document.images,im=>im.decode()));
        });
        await page.pdf({path:path.join(review,pdf),printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false});
        console.log('Printed '+pdf);
    }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1});
