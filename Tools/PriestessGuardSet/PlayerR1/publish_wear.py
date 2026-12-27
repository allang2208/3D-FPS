"""Install the modular entries after the independent world, owner, overlay and view packages are saved."""
from common import *
import copy, runpy

def install(file,before,doc):
    dest=BATCH/'Before'/file.name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():dest.write_bytes(before)
    encoded=(json.dumps(doc,indent=2,ensure_ascii=False)+'\n').encode('utf-8-sig' if before.startswith(b'\xef\xbb\xbf') else 'utf-8')
    if b'\r\n' in before:encoded=encoded.replace(b'\n',b'\r\n')
    if json.loads(before)==doc:return
    tmp=file.with_suffix('.pg_player_r1.tmp')
    tmp.write_bytes(encoded)
    if file.read_bytes()!=before:raise RuntimeError('Concurrent edit '+file.name)
    tmp.replace(file)

def main():
    f=DATA/'modular_outfits.json'
    raw=f.read_bytes()
    mod=json.loads(raw)
    cfg=DATA/'player_body.json'
    initial=cfg.read_bytes()
    body=json.loads(initial)
    own=[]
    wear=read(BATCH/'wear.json')
    promoted=read(BATCH/'Jason.json')
    saved=set(promoted)|{row['asset'] for row in wear.values()}
    def resolve(ref):
        if ref not in saved or not path_of(ref).exists():raise RuntimeError('Package not saved '+ref)
        return ref
    def asset(path):return resolve(BASE+'/'+path+'.'+path.split('/')[-1])
    for rig,scope in [('Jason',()),('Kaitlin',('body_variants','kaitlin'))]:
        items=(mod['body_variants']['kaitlin'] if scope else mod)['items']
        heads=(body['body_variants']['kaitlin'] if scope else body)['head_equipment']
        h=copy.deepcopy(heads[AT+'helmet'])
        h.update(static_mesh=asset('Helmet/Wear/SM_PG_Helmet_'+rig),
                 first_person_overlay=asset('Player/MI_HelmetVisor_PriestessGuard'))
        heads[PIECES[0]]=h
        own.append((*scope,'head_equipment',PIECES[0]))
        for part in PARTS[1:]:
            row=copy.deepcopy(items[AT+part.lower()])
            row['appearance_family']=KEY
            folder=part+'/Wear/'+rig+'/SK_PG_'+part+'_'+rig
            for k,v in row['rig_meshes'].items():
                if k!=rig:row['rig_meshes'][k]=resolve(first_person(v))
            row['rig_meshes'][rig]=asset(folder+('_world' if part=='Cuirass' else ''))
            if part=='Cuirass':
                row['wear_mode']='priestess_guard_plate_robe'
                row['owner_body_meshes'][rig]=asset(folder+'_owner')
                if not wear['SK_PG_Cuirass_Kaitlin_owner'].get('chaos_bound'):raise RuntimeError('Drape not saved')
            if part=='Legs':
                for shoe,form in row['shoe_fit_meshes'].items():
                    form[rig]=asset(folder if '_short_' in form[rig] else folder+'_boot')
            items[PREFIX+part.lower()]=row
        for row in items.values():
            for entry in [row,row.get('pants_underlayer_default',{})]:
                shoes=entry.get('shoe_fit_meshes',{})
                if AT+'boots' in shoes:shoes[PIECES[4]]=copy.deepcopy(shoes[AT+'boots'])
            belts=row.get('shirt_fit_meshes',{})
            if AT+'cuirass' in belts:belts.setdefault(PIECES[1],copy.deepcopy(belts[AT+'cuirass']))
    install(f,raw,mod)
    backup=BATCH/'Before/player_body.json'
    if not backup.exists():backup.write_bytes(initial)
    if body!=json.loads(initial):
        commit=runpy.run_path(str(PROJECT/'Tools/PlayerBody/config_transaction.py'))['commit']
        commit(cfg,initial,body,owned_paths=own,producer=__file__)
    write(BATCH/'outfit.json',dict(owned=own,assets=sorted(saved),items=PIECES,game_tested=False))
    print('Guard 3P, owner, head, 1P, boot and belt routes installed',len(saved))
if __name__=='__main__':main()
