"""Build independent pickup models and 4 planting footprints, without opening UE."""
from pathlib import Path
import json,sys,hashlib,subprocess,re
MASTER=Path('SourceAssets/ProductionMasters_20261228/FieldWorks/FW-PLOTS-R01')
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')


def sha(path):
    with path.open('rb')as s:return hashlib.file_digest(s,'sha256').hexdigest()


def load(p):return json.loads(p.read_bytes())


def compile_plots(rules,bed,layout,models,harvest):
    # The 16 saved cells remain addressable. Only new planting uses the four masks.
    dims={k:int(re.search(r'\b'+k+r'\s*=\s*(\d+)\s*;',layout)[1])for k in ['Columns','StorageColumns','CellsPerPlot']}
    side=dims['StorageColumns'];grid=dims['Columns'];width=side//grid
    if side!=4 or grid!=2 or width**2!=dims['CellsPerPlot']:raise ValueError('Reconcile the layout policy')
    origins=[[x*100,-y*100,z*100]for x,y,z in (s['position_m']for s in bed['plant_slots'])]
    if len(origins)!=side**2 or origins!=rules['slots_cm']:raise ValueError('Bed and planting transforms disagree')
    slots=[]
    for row in range(grid):
        for col in range(grid):
            pos=row*width*side+col*width
            indices=[pos+x*side+y for x in range(width)for y in range(width)]
            centre=[sum(origins[i][component] for i in indices)/len(indices)for component in range(3)]
            mask=sum(1<<i for i in indices)
            if mask!=0x33<<pos:raise ValueError(pos)
            slots.append(dict(plot=row*grid+col,anchor=pos,indices=indices,mask=mask,rootCm=centre))
    outputs={}
    named={item['id']:item for item in harvest['assets']}
    for crop in rules['crops']:
        if crop['footprint']!=[width,width]:raise ValueError(crop['id'])
        key=crop['id'];pickup=named[crop['output_item']]
        for entry in models['crops'][key]['variants'].values():
            if set(entry['stages'])!={'1','2','3'}:raise ValueError(key)
        outputs[key]=dict(variants=models['crops'][key]['variants'],pickup=harvest['asset_root']+'/Meshes/'+pickup['name']+'.'+pickup['name'],
                         plantingItem=crop['input_item'],output=crop['output_item'],count=crop['output_count'],seconds=crop['growth_seconds'])
    if set(outputs)!=set(named)or len(named)!=4:raise ValueError('Crop coverage')
    return dict(storage=origins,plots=slots,recipes=outputs,consumer=models['gameplay_consumer'],
                network=models['gameplay_network_implemented'],savedIdentity='retain existing IDs, footprint, pose and UTC time')


def create(project,destination,binary=BLENDER):
    if destination.resolve()!=destination.absolute() or destination.exists():
        raise ValueError('An unused physical directory is required')
    idx=load(project/MASTER/'index.json')
    destination.mkdir(parents=True)
    for rel,digest in idx['inputs'].items():
        if sha(project/rel)!=digest:raise ValueError('Production file changed: '+rel)
    script=project/'SourceAssets/CropHarvest20261111/build_harvest.py'
    with (destination/'blender.log').open('xb')as log:
        subprocess.run([str(binary),'--background','--factory-startup','--disable-autoexec','--threads','4',
                        '--python-exit-code','1','--python',str(script),'--',str(destination/'Harvest')],
                       cwd=destination,check=True,stdout=log,stderr=subprocess.STDOUT,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    master=project/MASTER
    harvest=load(destination/'Harvest/manifest.json')
    rules=load(master/'inputs/planting_rules.json')
    if sha(master/'inputs/bed.json')!=rules['slot_source_sha256']:raise ValueError('Slot source changed')
    plots=compile_plots(rules,load(master/'inputs/bed.json'),(master/'inputs/layout.h').read_text('utf-8-sig'),
                        load(master/'inputs/crop_models_v3.json'),harvest)
    out=destination/'plot-bindings.json'
    out.write_text(json.dumps(plots,ensure_ascii=False,indent=2),encoding='utf-8')
    return dict(editables=len(list((destination/'Harvest/Blends').glob('*.blend'))),
                meshes=len(list((destination/'Harvest/Models').glob('*.fbx'))),hash=sha(out),
                anchors=[t['anchor']for t in plots['plots']],masks=[t['mask']for t in plots['plots']])


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('new_directory',type=Path)
    parser.add_argument('--blender',type=Path,default=BLENDER)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[4]
    target=args.new_directory.absolute()
    if target.parent!=root/'Work':raise ValueError('Use a new project Work subdirectory')
    print(json.dumps(create(root,target,args.blender),indent=2))
