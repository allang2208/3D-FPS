"""Private development-only T8 network and frame-time observer. Run from the project root."""
from pathlib import Path
here=Path(__file__).resolve().parent
ref=here.parents[1]/'Closeout20261220'
old=(ref/'observer.inl').read_text(encoding='utf-8-sig')
asm=old[:old.index('    static UStaticMeshComponent* Part')]+old[old.index('    void Solver'):old.index('    bool Net(')]
asm=asm.replace('if(!(Mesh.StartsWith(TEXT("SM_BC"))','if(!(Mesh.StartsWith(TEXT("SM_CR"))||Mesh.StartsWith(TEXT("SM_BC"))')
asm='#include "InputKeyEventArgs.h"\n#include "StaticMeshResources.h"\n'+asm+(here/'observer.inl').read_text(encoding='utf8')
asm+=old[old.index('    bool Tick(float)'):]
raw=(ref/'host.py').read_text(encoding='utf-8-sig').replace("src=here.parent/'PlanA50/Review'","src=here.parents[1]/'PlanA50/Review'").replace("code=(here/'observer.inl').read_text(encoding='utf8')","code=asm")
exec(compile(raw,'T8 isolated host','exec'))
