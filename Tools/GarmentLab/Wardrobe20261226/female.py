from arms import *
def main(ver):
    inv=read(batch/'Routed/inventory.json')
    doc=read(batch/('Routed' if ver=='Draft' else ver)/'modular_outfits.json')
    mo=rigged(doc,'Kaitlin')
    out=review/ver/'Kaitlin'
    rows={}
    for g in inv['sets']:
        rows[g['id']]={}
        for r in pg.paths:
            shared=all(mo['items'][g['pieces'][j]]['rig_meshes'][r]==doc['items'][g['pieces'][j]]['rig_meshes'][r] for j in (1,3))
            if shared and g['id'] not in ('ranger_field','bandit_marksman'):
                rows[g['id']][r]='shared'
                continue
            file=out/g['id']/(r+'.json')
            z=read(file) if file.is_file() else check(g,r,'Kaitlin',mo,ver=='Draft')
            save(file,z)
            rows[g['id']][r]={k:z[k]for k in ('samples','wrist_missing','arm_missing','cuff_missing')}
            print(g['id'],r,rows[g['id']][r],flush=True)
    save(out/'index.json',rows)
if __name__=='__main__':main(sys.argv[1])
