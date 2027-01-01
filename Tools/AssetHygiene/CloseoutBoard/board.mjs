// All workbook edits use the bundled Spreadsheet API. Input is a single prepared transaction.
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';
import fs from 'node:fs/promises';
const [src, dest, plan] = process.argv.slice(2);
const {init,tabs,head,changes,sizes,limit,note,counts}=JSON.parse(await fs.readFile(plan,'utf8'));
const w=await SpreadsheetFile.importXlsx(await FileBlob.load(src));
// Resolve the imported workbook's cross-sheet lookups before adding new dependencies.
const old=w.worksheets.getItem('自动步枪');
console.log('原表',old.getRange('C6:E6').values);
w.recalculate();
console.log('原表重算',old.getRange('C6:E6').values);
const sheets=tabs.map(t=>init?w.worksheets.add(t):w.worksheets.getItem(t)),s=sheets[0];
const col=i=>String.fromCharCode(65+i);
const style=(color,text,h,bold=false,sz=10)=>({fill:color,font:{color:text,size:sz,bold},verticalAlignment:'center',wrapText:true,rowHeight:h});
const put=(sh,a,v)=>sh.getRange(a).values=[[v]];
const fx=(a,v)=>s.getRange(a).formulas=[['='+v]];
const widths=[[18,24,52,13,10,27,15,48,55,36,14,15,13,13,17,52,38,24],
 [19,15,25,25,16,35,51,50,15,54],[42,15,25,19,32,35,21,49,41,15,54]];
const last=i=>col(head[i].length-1);
if(init){
  put(w.worksheets.getItem('手枪'),'A12',note);
  for(const [j,sh]of sheets.entries()){
    const r=j?1:5;
    sh.showGridLines=false;sh.freezePanes.freezeRows(r);sh.freezePanes.freezeColumns(2);
    widths[j].forEach((n,i)=>sh.getRange(col(i)+'1').format.columnWidth=n);
    const hdr=sh.getRange('A'+r+':'+last(j)+r);hdr.values=[head[j]];
    if(j){const tb=sh.tables.add('A1:'+last(j)+(sizes[j]+1),true,j===1?'PistolPairs':'PistolParts');tb.style='TableStyleMedium2';tb.showFilterButton=true;}
    hdr.format={...style('#123F53','#FFFFFF',32,true,11),horizontalAlignment:'center'};
  }
  for(const [r,label] of [[1,'近期收束待办    /    分会话登记与逐项核销'],[2,'先查历史和在办范围，再登记、认领。制作源的勾只覆盖对应版本。下列手枪专项留待指令，明细见后两页。'],[4,'从 Docs/Production/CloseoutWorkflow.md 进入。先登记所有分项，逐项写回证据。受阻保留现场，未获授权不启动试玩。']]){
    const area=s.getRange('A'+r+':H'+r);area.merge();put(s,'A'+r,label);
    area.format=r===1?style('#123F53','#FFFFFF',40,true,17):style('#E6F1F4','#234454',29,false,10);
  }
  const summary=s.getRange('A3:H3');
  summary.format={...style('#D9EFE7','#115849',31,true,11),horizontalAlignment:'center'};
  for(const [a,b,v,f] of [['A','B','已登记','COUNTA(A6:A'+(5+limit)+')'],['C','D','已结项','COUNTIF(E6:E'+(5+limit)+',"✓")'],['E','F','未结','B3-D3'],['G','H','受阻','COUNTIF(D6:D'+(5+limit)+',"受阻")']]){
    put(s,a+'3',v);fx(b+'3',f);
  }
}
for(const [j,r,values,fresh]of changes){
  const sh=sheets[j],range=sh.getRange('A'+r+':'+last(j)+r);
  if(fresh){
    range.format=style(r%2?'#F0F5F9':'#EAF5F2','#203A4E',j?56:92);
    if(!j)sh.getRange('A'+r+':B'+r).format.font={color:'#164A63',size:10,bold:true};
  }
  if(j){
    const start=j===1?8:9;
    if(init)range.values=[values];
    else sh.getRange(col(start)+r+':'+last(j)+r).values=[values.slice(start)];
    const label=values[start];
    sh.getRange(col(start)+r).format.font={color:label==='待核验'?'#935811':label==='受阻'?'#A33431':'#076248',size:10,bold:true};
    if(init&&((j===2&&values[6]==='规则排除')||(j===1&&['反向限制','待判定'].includes(values[4])))){
      const tag=sh.getRange((j===1?'E':'G')+r);tag.format.fill='#FFEACC';tag.format.font={bold:true,color:'#854918',size:10};
    }
  }else{
    sh.getRange('A'+r+':D'+r).values=[values.slice(0,4)];
    sh.getRange('F'+r+':R'+r).values=[values.slice(5).map(x=>x||null)];
    const status=values[3];
    sh.getRange('D'+r+':E'+r).format={...style(status==='已完成'?'#C9EFDB':status==='受阻'?'#FBE3DC':status==='进行中'?'#D0E8FF':'#FFF1D4',status==='已完成'?'#00634E':status==='受阻'?'#A33431':'#674910',92,true,11),horizontalAlignment:'center'};
    const lines=values.map((x,i)=>x.split('\n').reduce((n,y)=>n+Math.max(1,Math.ceil(y.length/(0.77*widths[j][i]))),0));
    range.format.rowHeight=Math.min(408,Math.max(68,14*Math.max(...lines)+6));
    const prod='AND(G@="制作收束",K@="通过",OR(L@="已迁移",L@="无替换"),M@="通过",N@="通过",OR(O@="已人工清退",O@="无需清退",O@="已移交 trash"))';
    let audit='G@="专项核验"';
    if(counts[values[0]]){
      const [t,n]=counts[values[0]],ref="'"+tabs[t]+"'!",end=sizes[t]+1;
      const f=(x)=>ref+'$'+x+'$2:$'+x+'$'+end;
      const checked=v=>'COUNTIFS('+f('B')+',A@,'+f(t===1?'I':'J')+',"'+v+'",'+f(t===1?'J':'K')+',"<>"' +')';
      audit='AND('+audit+','+checked('通过')+'+'+checked('确认排除')+'='+n+')';
    }
    fx('E'+r,('IF(AND(D@="已完成",F@<>"",P@<>"",OR('+audit+','+prod+')),"✓","")').replaceAll('@',String(r)));
  }
}
w.recalculate();
console.log('写入后',old.getRange('C6:E6').values);
await (await SpreadsheetFile.exportXlsx(w)).save(dest);
const read=await SpreadsheetFile.importXlsx(await FileBlob.load(dest));
console.log((await read.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:3},maxChars:190})).ndjson);
console.log(read.worksheets.getItem(tabs[0]).getRange('A3:H3').values[0]);
for(const [j,sheetName]of tabs.entries()){
  const first=changes.find(x=>x[0]===j);
  if(!first)continue;
  const r=init?1:Math.max(1,first[1]-1),end=Math.min(r+(j?5:10),sizes[j]+(j?1:5));
  const png=await read.render({sheetName,range:'A'+r+':'+(j===0?'H':last(j))+end,scale:j?.66:.78,format:'png'});
  await fs.writeFile('preview-'+j+'.png',new Uint8Array(await png.arrayBuffer()));
}
