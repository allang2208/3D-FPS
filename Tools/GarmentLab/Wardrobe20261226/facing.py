"""Only de-duplicate zero-area faces on the view-body waist lining, with identical cloth-section coverage."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from author import *
from drape import cloth
def run():
    for sex in ('Jason','Kaitlin'):
        for g in ('observatory_scholar','archmage'):
            ref=before['wear'][sex][g]['owner']
            stamp=before['assets'][key(ref)]['sha256']
            if sha(disk(ref))!=stamp:raise RuntimeError(ref)
            name='SK_ViewLining_'+sex+'_'+g
            folder=dest+'/Owner'
            if completed(folder+'/'+name,stamp):continue
            old=load(ref);initial=cloth(old)
            updated=A.duplicate_asset(name,folder,old)
            if not updated:raise RuntimeError(ref)
            moved=u.GuardPoseLibrary.clean_surface(updated,0,'',None)
            if moved<1 or initial!=cloth(updated) or updated.skeleton!=old.skeleton:raise RuntimeError((ref,moved,initial,cloth(updated)))
            persist(updated,stamp,change='world',source=ref,reason=['cap_cleanup'],touched=moved,cloth=initial)
    save(root/'complete.json',dict(saved=len(saved)))
run()
