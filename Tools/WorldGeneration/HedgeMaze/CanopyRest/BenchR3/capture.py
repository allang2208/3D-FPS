"""R3 bench views, same room seed, camera basis and daylight as the approved T8 game review."""
from pathlib import Path
import os,sys,shutil
here=Path(__file__).resolve().parent
project=Path.cwd()
source=(here.parent/'GameR2/capture.py').read_text(encoding='utf-8-sig')
a=source.index('static const FView Views[]={')
b=source.index('""" + text[j:]',a)
views="""static const FView Views[]={
 {TEXT("Court"),{-1278.,1274.,824.},{67.,349.,57.},82.f},
 {TEXT("Seat"),{89.,981.,134.},{312.,1221.,43.},52.f},
 {TEXT("Low"),{417.,927.,78.},{313.,1220.,39.},53.f},
 {TEXT("Carving"),{357.,1109.,143.},{318.,1223.,65.},61.f},
 {TEXT("Pair"),{-70.,438.,183.},{-50.,1223.,53.},75.f},
 {TEXT("West"),{-172.,968.,116.},{-416.,1223.,41.},48.f},
 {TEXT("Trestle"),{486.,1136.,57.},{393.,1238.,34.},48.f},
 {TEXT("Garden"),{128.,899.,171.},{294.,1220.,54.},62.f},
 {TEXT("Along"),{-769.,965.,132.},{-392.,1223.,45.},48.f}
};
"""
source=source[:a]+views+source[b:]
source=source.replace("T8_JOB","CR_WORK")
observer="""        for(auto* P:Pools)
        {
            if(P && P->GetStaticMesh() && P->GetStaticMesh()->GetFName()==TEXT("SM_CR3_OakSeat"))
            {
                Record(FString::Printf(TEXT("OAK SEAT %s instances=%d"),*P->GetStaticMesh()->GetPathName(),P->GetInstanceCount()));
            }
        }
"""
source=source.replace("(base/'CourtObserver.cpp').write_text", "text=text.replace('        for (auto* Pool:Pools)',observer+'        for (auto* Pool:Pools)')\n(base/'CourtObserver.cpp').write_text")
exec(compile(source,'T8 camera','exec'))
if '--side' in sys.argv:
    dll='UnrealEditor-FPSGAME.dll'
    shutil.copy2(base.parent/'Native'/dll,base/'Final/Binaries/Win64'/dll)
print('Bench view host ready')
