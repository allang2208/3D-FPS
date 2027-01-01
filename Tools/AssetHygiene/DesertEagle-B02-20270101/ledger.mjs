import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';
import fs from 'node:fs/promises';
const [source, job] = process.argv.slice(2);
const req=JSON.parse(await fs.readFile(job,'utf8'));
const wb=await SpreadsheetFile.importXlsx(await FileBlob.load(source));
const debt=wb.worksheets.getItem('退役线索'),queue=wb.worksheets.getItem('归档交接');
const r=req.row,n=req.next;
if(debt.getRange('A'+r).values[0][0]!=='B-02'||debt.getRange('C'+r).values[0][0]!=='部分退役')throw new Error('B-02 changed');
debt.getRange('C'+r).values=[[req.state]];
debt.getRange('C'+r).format={fill:'#C9EFDB',font:{color:'#00634E',bold:true,size:10},horizontalAlignment:'center',verticalAlignment:'center'};
debt.getRange('F'+r+':G'+r).values=[[req.note,req.receipt]];
debt.getRange('F'+r+':G'+r).format.wrapText=true;
debt.getRange('A'+r+':H'+r).format.rowHeight=94;
const table=queue.tables.getItem('BackupQueue');
table.resize('A1:J'+n);
const row=queue.getRange('A'+n+':J'+n);
row.values=[req.line];
row.format={wrapText:true,verticalAlignment:'center',fill:'#EEF6FA',font:{color:'#173348',size:10},rowHeight:93};
for (const column of ['F','H']){
  const tag=queue.getRange(column+n);
  tag.format={fill:column==='F'?'#C9EFDB':'#FFF1D4',font:{color:column==='F'?'#00634E':'#674910',size:10,bold:true},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true};
  queue.getRange(column+'2:'+column+(n-1)).dataValidation.clear();
  queue.getRange(column+'2:'+column+n).dataValidation={rule:{type:'list',values:column==='F'?['待回读','通过','未通过']:['待用户转存','已确认转存','Y 盘已定位']}};
}
wb.recalculate();
await (await SpreadsheetFile.exportXlsx(wb)).save('candidate.xlsx');
const reopened=await SpreadsheetFile.importXlsx(await FileBlob.load('candidate.xlsx'));
for (const [sheetName,range,file] of [['退役线索','A'+r+':H'+r,'debt.png'],['归档交接','A'+n+':J'+n,'archive.png']]){
 const png=await reopened.render({sheetName,range,scale:.83,format:'png'});
 await fs.writeFile(file,new Uint8Array(await png.arrayBuffer()));
}
