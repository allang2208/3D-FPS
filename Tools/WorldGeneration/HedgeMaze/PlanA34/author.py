from pathlib import Path
import unreal as u
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
relatives=["Content/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf.uasset","Content/Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_Pavilion.uasset","Content/Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_CourtVotives.uasset","Content/Dungeons/HedgeMaze/PlanA33/M_HM_A33_CourtStone.uasset"]
names=['autumn.ush','pavilion.ush','votives.ush','masonry.ush']
shared=(recipe/"stone.ush").read_text(encoding="utf8")+"\n"
report={}
for rel,name in zip(relatives,names):
    path="/Game/"+rel[8:-7]
    disk=root/rel
    if not disk.resolve().is_relative_to(root.resolve()):raise RuntimeError("Shared package: "+path)
    clean(path)
    m=must(path)
    node=ed.get_material_property_input_node(m,u.MaterialProperty.MP_BASE_COLOR)
    if not isinstance(node,u.MaterialExpressionCustom):raise RuntimeError(path)
    before=node.get_editor_property("code").replace("\r","").strip()
    body=(recipe/name).read_text(encoding='utf8').strip()
    rock=name in ("pavilion.ush","masonry.ush")
    code=(shared if rock else '')+body
    if before!=code and hashlib.sha256(disk.read_bytes()).digest()!=hashlib.sha256((batch/"Before"/rel).read_bytes()).digest():
        raise RuntimeError("Stage diverged "+path)
    m.modify();node.modify()
    if rock and not any(str(q.get_editor_property("input_name"))=="LocalCm" for q in node.get_editor_property("inputs")):
        # The same model is used in several rotated HISM cells. Measure up from its own footing.
        wp=expression(m,u.MaterialExpressionWorldPosition,-1820,945)
        wp.set_editor_property("world_position_shader_offset",u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        space=u.MaterialPositionTransformSource
        lp=expression(m,u.MaterialExpressionTransformPosition,-1510,945,transform_source_type=space.TRANSFORMPOSSOURCE_WORLD,transform_type=space.TRANSFORMPOSSOURCE_INSTANCE)
        if not ed.connect_material_expressions(wp,"",lp,""):raise RuntimeError("Instance transform")
        connect_inputs(node,dict(LocalCm=lp))
    node.set_editor_property("code",code)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save(m)
    report[path]=dict(source=name,sha256=hashlib.sha256(disk.read_bytes()).hexdigest(),shader=hashlib.sha256(code.encode()).hexdigest())
    print("HM34 SAVED",path,flush=True)
receipt("materials",report)
