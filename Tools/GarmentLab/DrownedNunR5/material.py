"""Author-side controls. Static game output uses only the three default textures per section."""
import os,sys,bpy,json
from pathlib import Path
work=Path(os.environ['DN_WORK']);maps=work/'Maps';a=work/'Author';e=work/'Export'
rig=bpy.data.objects['DN_Rig_R5']
groups=json.loads((maps/'Material.json').read_text())['groups']
def focus(obj):
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
def driver(socket,name):
    f=socket.driver_add('default_value');d=f.driver;d.type='AVERAGE'
    v=d.variables.new();v.name='amount';v.type='SINGLE_PROP';v.targets[0].id=rig
    v.targets[0].data_path='["'+name+'"]'
def configure(editable):
    prefs=bpy.context.preferences.filepaths
    prefs.save_version=0
    if hasattr(prefs,'file_preview_type'):prefs.file_preview_type='NONE'
    for k in groups:
        m=bpy.data.materials['DN4_'+k];m.name='DN5_'+k;m.use_nodes=True
        nt=m.node_tree;nt.animation_data_clear();nt.nodes.clear()
        link=nt.links.new
        def node(typ,x,y,label=''):
            n=nt.nodes.new(typ);n.location=(x,y);n.label=label
            return n
        images={}
        def texture(tag,x,y):
            if tag in images:return images[tag]
            n=node('ShaderNodeTexImage',x,y,tag);n.width=227
            im=bpy.data.images.load(str(maps/k/(tag+'.png')),check_existing=False)
            im.name=k+' | '+tag
            if 'BaseColor' not in tag:im.colorspace_settings.name='Non-Color'
            if tag=='Fabric':im.alpha_mode='CHANNEL_PACKED'
            if editable:
                im.pack()
                im.filepath_raw='//../Maps/'+k+'/'+tag+'.png'
            n.image=im;images[tag]=n
            return n
        def mix(x,y,key,a,b):
            n=node('ShaderNodeMixRGB',x,y,key);n.blend_type='MIX'
            link(a,n.inputs[1]);link(b,n.inputs[2]);driver(n.inputs[0],key)
            return n.outputs[0]
        def layer(tag,y):
            if not editable:return texture(tag,-740,y).outputs[0]
            tex=[texture(p+tag,-1470,y+q).outputs[0] for p,q in
                    zip(('Reference','Soaked','Dry',''),(410,115,-180,-475))]
            clean=mix(-1120,y+180,'Wetness',*tex[:2])
            aged=mix(-1120,y-320,'Wetness',*tex[2:])
            return mix(-876,y-46,'Weathering',clean,aged)
        out=node('ShaderNodeOutputMaterial',620,165)
        bs=node('ShaderNodeBsdfPrincipled',200,185);bs.width=272
        link(bs.outputs[0],out.inputs['Surface'])
        link(layer('BaseColor',1080 if editable else 350),bs.inputs['Base Color'])
        p=node('ShaderNodeSeparateColor',-411,-91,'Occlusion · roughness · metallic')
        link(layer('ORM',-188 if editable else -38),p.inputs[0])
        link(p.outputs[1],bs.inputs['Roughness']);link(p.outputs[2],bs.inputs['Metallic'])
        group=node('ShaderNodeGroup',-90,-280);group.node_tree=bpy.data.node_groups['glTF Material Output']
        link(p.outputs[0],group.inputs['Occlusion'])
        norm=node('ShaderNodeNormalMap',-376,-1050 if editable else -527,'Tangent +Y')
        link(layer('NormalGL',-1430 if editable else -412),norm.inputs['Color'])
        link(norm.outputs[0],bs.inputs['Normal'])
        if editable:
            def mul(x,y,left,right,op='MULTIPLY'):
                n=node('ShaderNodeMath',x,y);n.operation=op
                for i,v in enumerate((left,right)):
                    if isinstance(v,float):n.inputs[i].default_value=v
                    else:link(v,n.inputs[i])
                return n.outputs[0]
            ctl=node('ShaderNodeValue',-420,-2023,'Wetness')
            driver(ctl.outputs[0],'Wetness')
            film=texture('WaterFilm',-741,-1737).outputs[0]
            amount=mul(-147,-1791,film,ctl.outputs[0])
            link(mul(60,-1720,amount,.23 if k=='00_Body' else .32),bs.inputs['Coat Weight'])
            bs.inputs['Coat IOR'].default_value=1.333
            bs.inputs['Coat Roughness'].default_value=.178 if k!='00_Body' else .147
            link(norm.outputs[0],bs.inputs['Coat Normal'])
            if k!='00_Body':
                fabric=texture('Fabric',-758,-2170)
                sep=node('ShaderNodeSeparateColor',-413,-2306);link(fabric.outputs[0],sep.inputs[0])
                dry=mul(-163,-2122,1.,ctl.outputs[0],'SUBTRACT')
                fluff=mul(57,-2280,sep.outputs[0],dry)
                fuzz=mul(316,-2254,sep.outputs[2],mul(295,-2460,fluff,1.6),'ADD')
                link(mul(559,-2185,fuzz,.44),bs.inputs['Sheen Weight'])
                bs.inputs['Sheen Roughness'].default_value=.68
        nt.nodes.active=images['BaseColor']
        print(m.name, 'editable' if editable else 'static',flush=True)
    focus(rig);bpy.context.view_layer.update()
if __name__=='__main__':
    configure(True)
    bpy.context.scene.render.fps=60
    bpy.context.scene.render.fps_base=1
    readme=bpy.data.texts.new('R5 | 操作说明')
    readme.write("""溺亡修女 · 沉陷圣泉迷苑
DN_Rig_R5 对象自定义属性，Wetness 调整干湿，Weathering 调整新增沉积和氧化。
材质预览或渲染模式显示滑杆效果。实体视图显示默认贴图。
姿态模式下选择 hand_l 或 hand_r 的骨骼自定义属性。五指分别控制，fan 张合，oppose 对掌。
手指可继续手动 FK，局部 X 正向握拳，grip_l / grip_r 是掌心参考点。
Volume 与 Automation 集合默认隐藏。导出动画前将手指叠加、扭转及辅助变形烘焙到实际输出骨上。
Drape 集合用于披纱、袖尾、裙摆和拖尾。第四集合为独立布料代理，未启用模拟。
母版用米，游戏 FBX 用厘米。未创建水盆、动作、UE 资产或运行时物理。
""")
    bpy.ops.wm.save_as_mainfile(filepath=str(a/'DrownedNun_R5.blend'),compress=True,relative_remap=False)
