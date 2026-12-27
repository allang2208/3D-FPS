const {chromium}=require('playwright');
const path=require('path'),{pathToFileURL}=require('url'),fs=require('fs');
(async()=>{
 let browser=await chromium.launch({headless:true,executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 try{
 let page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const dir=process.argv[2];
 await page.goto(pathToFileURL(path.resolve(dir,'index.html')).href);
 await page.waitForSelector('#sets button',{timeout:4500});
 let result=await page.evaluate(async()=>{
  const wait=async()=>Promise.all([document.querySelector('#old').decode(),document.querySelector('#updated').decode()]);
  let n=0,groups=[];
  for(let i=0;i<document.querySelectorAll('#sets button').length;i++){
    document.querySelectorAll('#sets button')[i].click();
    const name=document.querySelector('#title').textContent;
    let count=0;
    for(let j=0;j<document.querySelectorAll('#modes button').length;j++){
      document.querySelectorAll('#modes button')[j].click();
      for(let k=0;k<document.querySelectorAll('#shots button').length;k++){
        document.querySelectorAll('#shots button')[k].click();await wait();
        if(!document.querySelector('#updated').src.includes('/Release/Studio/'))throw Error('missing approved source');
        n++;count++;
      }
    }
    groups.push([name,count]);
  }
  document.querySelectorAll('#sets button')[3].click();
  document.querySelectorAll('#modes button')[1].click();await wait();
  document.querySelector('#range').value=65;
  document.querySelector('#range').dispatchEvent(new Event('input'));
  return {n,groups,split:document.querySelector('#plate').style.getPropertyValue('--x')};
 });
 if(result.n!==441 || result.groups.length!==14||result.split!=='65%'||errors.length)throw Error(JSON.stringify({result,errors}));
 await page.screenshot({path:path.join(dir,'Release','viewer.png')});
 fs.writeFileSync(path.join(dir,'Release','viewer.json'),JSON.stringify(result,null,2));
 console.log(result);
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
