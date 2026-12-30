"""Upgrade the existing P18 receiver's two OLED islands. No texture or mesh rebake."""
import json,sys,shutil
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
work=root/'Work/G18Pulse18_20261229/Game_R19'
src=Path(__file__).resolve().parent
asset='/Game/Weapons/G18/Pulse18_20261229/Materials/M_P18_Receiver'
file=root/'Content'/((asset[6:])+'.uasset')
backup=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18Pulse18_20261229/Game_R19')/'Before'/'Content'/file.relative_to(root/'Content')
backup.parent.mkdir(exist_ok=True,parents=True)
if not backup.exists(): shutil.copy2(file,backup)
mat=u.EditorAssetLibrary.load_asset(asset)
lib=u.MaterialEditingLibrary
base=u.MaterialProperty.MP_BASE_COLOR
glow=u.MaterialProperty.MP_EMISSIVE_COLOR
old=[lib.get_material_property_input_node(mat,p) for p in (base,glow)]
if not all(old): raise RuntimeError('P18 base and emission inputs required')
# Rows are 5x7; packing by column avoids dynamic texture loads for small lettering.
letters={
 '0':[14,17,19,21,25,17,14],'1':[4,12,4,4,4,4,14],'2':[14,17,1,2,4,8,31],
 '3':[30,1,1,14,1,1,30],'4':[2,6,10,18,31,2,2],'5':[31,16,16,30,1,1,30],
 '6':[14,16,16,30,17,17,14],'7':[31,1,2,4,8,8,8],'8':[14,17,17,14,17,17,14],
 '9':[14,17,17,15,1,1,14],'/':[1,1,2,4,8,16,16],'H':[17,17,17,31,17,17,17],
 'U':[17,17,17,17,17,17,14],'N':[17,25,25,21,19,19,17],'T':[31,4,4,4,4,4,4],
 'P':[30,17,17,30,16,16,16],'L':[16,16,16,16,16,16,31],'S':[15,16,16,14,1,1,30],
 'E':[31,16,16,30,16,16,31],'F':[31,16,16,30,16,16,16],'A':[14,17,17,31,17,17,17],'I':[14,4,4,4,4,4,14]}
font=','.join('uint2(%du,%du)'%(sum(v<<5*i for i,v in enumerate(rows[:4])),sum(v<<5*i for i,v in enumerate(rows[4:]))) for rows in letters.values())
# Unreal's V is inverted relative to the Blender UV atlas.
mask="""
float2 px=UV*4096.0;
float rightFace=step(px.y,619.0);
float2 p=float2(px.x-3852.0, px.y-lerp(750.0,490.0,rightFace));
if(Code<0.5 || abs(p.x)>190.0 || abs(p.y)>76.0) return Original;
p.x*=1.0-2.0*rightFace;
"""
emit=mask+"""
uint data=(uint)(Code+0.5);
uint status=data/128u;
uint level=(data/16u)%8u;
uint stacks=data%16u;
float3 color=level>=5u?float3(1,.028,.065):level==4u?float3(1,.20,.022):
 level==3u?float3(1,.67,.04):level==2u?float3(.22,.94,1):float3(.035,.82,.83);
if(status==1u)color=float3(.68,1,1);
if(status==2u)color=float3(1,.055,.095);
float2 q=p/float2(338,132)+.5;
float edge=saturate(1-abs(p.y)/99.);
float3 ink=color*(.008+.028*edge);
float t=View.GameTime;
float pulse=0.5+0.5*sin(t*(6.+1.85*level));
float band=1.-smoothstep(1.,3.,abs(p.y+61.));
ink+=color*band*(.24+.7*exp(-abs(q.x-frac(t*.72))*10.));
uint count=status==2u?8u:(status==0u && level>=4u?4u:5u);
float pitch=315./float(count);
float2 v=float2((p.x+157.5)/pitch,(p.y+43.)/10.8);
int k=clamp(int(floor(v.x)),0,int(count)-1);
uint id=k==0?stacks/10u:k==1?stacks%10u:k==2?10u:k==3?1u:5u;
if(status==2u){const uint a[8]={19u,16u,20u,14u,16u,21u,13u,18u};id=a[k];}
else if(status==1u){const uint a[5]={15u,12u,16u,17u,18u};id=a[k];}
else if(level>=4u){const uint a[4]={11u,12u,13u,14u};id=a[k];}
const uint2 glyphs[22]={FONT};
uint2 bits=glyphs[min(id,21u)];
float2 cell=float2((v.x-k)*6.2-.6,v.y);
int2 ij=int2(floor(cell));
uint row=(uint)clamp(ij.y,0,6);
uint b=row<4u?bits.x:bits.y;
uint val=(b>>((row%4u)*5u+4u-(uint)clamp(ij.x,0,4))) & 1u;
float bar=1.-smoothstep(.42,.51,max(abs(frac(cell.x)-.5),abs(frac(cell.y)-.5)));
if(all(ij>=0) && ij.x<5 && ij.y<7)ink+=color*val*(1.22+.74*bar+.14*pulse);
float rail=(p.x+160.)/320.*15.;
float light=step(floor(rail)+1.,float(stacks));
if(rail>=0. && rail<15. && abs(p.y-51.)<5. && frac(rail)<.82)
 ink+=color*(.10+light*(1.08+.38*pulse));
return ink;
""".replace('FONT',font)
code=[mask+'return float3(.008,.019,.024);',emit]
if all(isinstance(x,u.MaterialExpressionCustom) and x.get_editor_property('description').startswith('Pulse19_') for x in old):
    for n,c in zip(old,code):n.set_editor_property('code',c)
else:
    cp=lib.create_material_expression(mat,u.MaterialExpressionScalarParameter,30,-920)
    cp.set_editor_property('parameter_name','PulsePanelWord')
    cp.set_editor_property('use_custom_primitive_data',True)
    cp.set_editor_property('primitive_data_index',29)
    uv=lib.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,30,-820)
    for i,prop in enumerate((base,glow)):
        n=lib.create_material_expression(mat,u.MaterialExpressionCustom,500,-140-i*450)
        n.set_editor_property('description',['Pulse19_Polarizer','Pulse19_Emissive'][i])
        n.set_editor_property('code',code[i])
        n.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
        args={'Original':old[i],'UV':uv,'Code':cp}
        pins=[]
        for k in args:
            pin=u.CustomInput();pin.set_editor_property('input_name',k);pins.append(pin)
        n.set_editor_property('inputs',pins)
        for key,node in args.items():
            if not lib.connect_material_expressions(node,'',n,key):raise RuntimeError(key)
        if not lib.connect_material_property(n,'',prop):raise RuntimeError(str(prop))
# R20. The R5 glyph ink was also baked into the PBR response. Keep the
# glass continuous on an active screen, while retaining the static idle art.
inputs=lib.get_inputs_for_material_expression(mat,lib.get_material_property_input_node(mat,base))
uv=next(p for p in inputs if isinstance(p,u.MaterialExpressionTextureCoordinate))
cp=next(p for p in inputs if isinstance(p,u.MaterialExpressionScalarParameter))
pre=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18Pulse18_20261229/Game_R20')/'Before'/'Content'/file.relative_to(root/'Content')
pre.parent.mkdir(parents=True,exist_ok=True)
if not pre.exists():shutil.copy2(file,pre)
for number,(prop,tag,value,dim) in enumerate((
    (u.MaterialProperty.MP_ROUGHNESS,'Gloss','0.29',1),
    (u.MaterialProperty.MP_METALLIC,'Glass','0.0',1),
    (u.MaterialProperty.MP_NORMAL,'GlassNormal','float3(0.,0.,1.)',3),
    (u.MaterialProperty.MP_AMBIENT_OCCLUSION,'GlassAO','0.87',1))):
    p=lib.get_material_property_input_node(mat,prop)
    if p is None:raise RuntimeError('Missing P18 input '+tag)
    if isinstance(p,u.MaterialExpressionCustom) and p.get_editor_property('description')=='Pulse20_'+tag:
        continue
    name=lib.get_material_property_input_node_output_name(mat,prop) or ''
    n=lib.create_material_expression(mat,u.MaterialExpressionCustom,800,164+number*270)
    n.set_editor_property('description','Pulse20_'+tag)
    n.set_editor_property('code',mask+'return '+value+';')
    n.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
    pins=[]
    for key in ('Original','UV','Code'):
        pin=u.CustomInput();pin.set_editor_property('input_name',key);pins.append(pin)
    n.set_editor_property('inputs',pins)
    for key,node,output in (('Original',p,name),('UV',uv,''),('Code',cp,'')):
        if not lib.connect_material_expressions(node,output,n,key):raise RuntimeError(tag+' '+key)
    if not lib.connect_material_property(n,'',prop):raise RuntimeError(tag)
lib.recompile_material(mat)
if not u.EditorAssetLibrary.save_loaded_asset(mat,False):raise RuntimeError('cannot save P18 receiver')
(work/'display_glass.json').write_text(json.dumps(dict(asset=asset,cpd=29,backup=str(backup),saved=True),indent=2),encoding='utf8')
