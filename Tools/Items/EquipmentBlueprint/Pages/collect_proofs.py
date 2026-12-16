from pathlib import Path
from pypdf import PdfReader,PdfWriter
import sys,json
review=Path(sys.argv[1])
merged=review/'20261215-MetalOnly'
merged.mkdir(exist_ok=True,parents=True)
book=PdfWriter()
book.add_metadata({'/Title':'装备设计图册 · 卷二 · 自动步枪与机枪','/Subject':'20261215 十幅图稿 · 新制作用料'})
for folder,title,pdf in [('Rifles','自动步枪','RifleFolio'),('MachineGuns','机枪','MachineGunFolio')]:
    source=review/('20261215-'+folder+'-NoWood')/(pdf+'.pdf')
    pages=json.loads((Path(__file__).parent/folder/'pages.json').read_text(encoding='utf8'))
    inventory=json.loads((Path(__file__).resolve().parents[4]/'Content/ColdSteelData/items.json').read_text(encoding='utf-8-sig'))
    offset=len(book.pages)
    book.append(str(source),import_outline=False)
    parent=book.add_outline_item(title,offset)
    for n,entry in enumerate(pages):
        book.add_outline_item('%02d  %s'%(n+1,inventory[entry['id']]['name']),offset+n,parent=parent)
book.write(str(merged/'Volume-II.pdf'))
print(merged/'Volume-II.pdf')
