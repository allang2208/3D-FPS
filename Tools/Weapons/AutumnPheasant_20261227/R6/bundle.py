from paths import *
from zipfile import ZipFile,ZIP_STORED
import shutil
page=MOV/'Review.html'
page.write_text(page.read_text(encoding='utf8').replace('Cycles_1580.png','AP_All_60_1580.jpg'),encoding='utf8')
html=page.read_text(encoding='utf8')
if 'Pocket_Before_After.png' not in html:
    html=html.replace('<footer>','<footer><a style="color:#e8c68f" href="Pocket_Before_After.png">装弹孔同机位对比</a>　 ·　<a style="color:#e8c68f" href="Pocket_States.png">三种装填状态</a>　 ·　<a style="color:#e8c68f" href="Cycles_Pocket.png">孔口细节</a>　 ·　')
    page.write_text(html,encoding='utf8')
with ZipFile(WORK/'AutumnPheasant_R6.zip','w',compression=ZIP_STORED,allowZip64=True) as out:
    out.write(HERE/'README.md','README.md')
    for root,target in [(MASTER,'R6'),(FINAL,'Motion_R4')]:
        for f in root.rglob('*'):
            if f.is_file() and f.suffix in ('.blend','.json','.png','.wav'):out.write(f,target+'/'+f.relative_to(root).as_posix())
    for name in ('Review.html','AP_All_60.mp4','AP_Loading_05x.mp4','Pocket_Before_After.png','Pocket_States.png','Cycles_POV.png','Cycles_Pocket.png','AP_Top.png','AP_All_60_1580.jpg'):
        out.write(MOV/name,'Review/'+name)
print('Packed',WORK/'AutumnPheasant_R6.zip')
