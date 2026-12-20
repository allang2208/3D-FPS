import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";
const [dataRoot, directory, outputDir]=process.argv.slice(2);
const data=JSON.parse(await fs.readFile(path.join(dataRoot,"models_summary.json"),"utf8"));
const font="Helvetica Neue", ink="#173F43", accent="#206863", tint="#DBEAE6";
const wb=Workbook.create({defaultFont:font});
const table=wb.worksheets.add("石块数值"), shots=wb.worksheets.add("模型截图");
function title(ws,end,title){
    ws.showGridLines=false;
    ws.getRange("A1:A20").format.columnWidth=2;
    ws.getRange("B2").values=[[title]];
    ws.getRange("B2:"+end+"2").format.font={name:font,size:14,bold:true,color:ink};
    ws.getRange("B2:"+end+"2").format.borders={bottom:{style:"thin",color:"#A6CCC5"}};
    ws.getRange("B2").format.rowHeight=27;
    ws.getRange("B3").values=[[ws.name]];
    ws.getRange("B3").format.font={name:font,size:10,color:accent};
    ws.getRange("B4").format.rowHeight=7;
}
title(table,"G","丘陵采集石块的生命值和基础掉落");
const last=6+data.length;
for(const [col,width] of Object.entries({B:15,C:26,D:19,E:19,F:19,G:19})){
    table.getRange(col+"2:"+col+"21").format.columnWidth=width;
}
table.getRange("B5").values=[["同款模型因摆放尺寸不同而变化。下表取丘陵河湖、池塘和修复后采石场的实际布点范围。"]];
table.getRange("B5:G5").format.font={name:font,size:10,italic:true,color:"#496467"};
table.getRange("B5:G5").format.rowHeight=23;
const range=table.getRange("B6:G"+last);
range.values=[["图号","模型","最低生命值","最高生命值","最少石块","最多石块"],...data.map(r=>[r.code,r.name,r.hp_min,r.hp_max,r.drop_min,r.drop_max])];
range.format.font={name:font,size:10,color:"#193339"};
range.format.verticalAlignment="center";
range.format.rowHeight=23;
const tbl=table.tables.add("B6:G"+last,true,"StoneResourceModels");
tbl.showFilterButton=true;
tbl.style="TableStyleLight1";
tbl.showBandedRows=false;
table.getRange("D7:G"+last).setNumberFormat("#,##0");
table.getRange("D7:G"+last).format.horizontalAlignment="right";
for(let i=7;i<=last;i++){
    table.getRange("B"+i+":G"+i).format.fill=i%2?"#F0F6F4":"#FFFFFF";
    table.getRange("B"+i).format.font={name:font,size:10,color:accent,bold:true};
}
const h=table.getRange("B6:G6");
h.format.fill=ink;
h.format.font={name:font,color:"#FFFFFF",size:10,bold:true};
h.format.rowHeight=24;
h.format.horizontalAlignment="center";
table.freezePanes.freezeRows(6);
for(const [idx,text] of [[19,"新增岸岩按水平跨度满 1 米纳入采集。原四款花岗岩保留采集资格。"],[20,"宽度或深度达到 165 厘米，或高度达到 98 厘米时，基础掉落 2 块，其余掉落 1 块。"],[21,"数据来自丘陵地图的采集规则和实例尺寸，未计入工具改造或额外产量。按图号在第二页查看模型。"]]){
    table.getRange("B"+idx).values=[[text]];
    table.getRange("B"+idx+":G"+idx).format.font={name:font,size:10,color:"#455F65"};
    table.getRange("B"+idx).format.rowHeight=18;
}
title(shots,"F","丘陵可采集石块图鉴");
for(const c of ["B","D","F"])shots.getRange(c+"1:"+c+"16").format.columnWidthPx=316;
for(const c of ["C","E"])shots.getRange(c+"1:"+c+"16").format.columnWidth=2;
for(let i=0;i<data.length;i++){
    const r=data[i], col=["B","D","F"][i%3], n=5+3*Math.floor(i/3);
    const img=await fs.readFile(path.join(directory,"Models",r.code+".png"));
    const label=shots.getRange(col+n);
    label.values=[[r.code+"    "+r.name]];
    label.format.font={name:font,size:10,bold:true,color:ink};
    label.format.fill=tint;
    label.format.verticalAlignment="center";
    label.format.horizontalAlignment="center";
    label.format.rowHeight=22;
    const photo=shots.getRange(col+(n+1));
    photo.format.rowHeightPx=218;
    shots.getRange(col+(n+2)).format.rowHeight=10;
    shots.images.add({dataUrl:"data:image/png;base64,"+img.toString("base64"),anchor:{from:{row:n,col:1+2*(i%3)},extent:{widthPx:314,heightPx:215}}});
}
wb.recalculate();
await fs.mkdir(outputDir,{recursive:true});
const output=await SpreadsheetFile.exportXlsx(wb);
await output.save(path.join(outputDir,"丘陵石块图鉴.xlsx"));
console.log("Saved model summary",data.length);
