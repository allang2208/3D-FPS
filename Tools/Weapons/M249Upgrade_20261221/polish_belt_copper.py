"""Tiny polish: tone down M855 green bullet tip on M_M249_26_BeltCopper to muted authentic military dark olive-green at very nose (UV.V > 0.80)."""
import unreal as u
M = u.MaterialEditingLibrary
E = u.EditorAssetLibrary
m = u.load_asset("/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltCopper")
assert m is not None
M.delete_all_material_expressions(m)
def nd(cls, x, y, **props):
    e = M.create_material_expression(m, cls, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e
def wire(a, ap, b, bp): assert M.connect_material_expressions(a, ap, b, bp)
def plug(expr, prop, pin=""): assert M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop))

w_param = nd(u.MaterialExpressionScalarParameter, -600, -560, parameter_name="WeaponWetness", default_value=0.0)
bc_out  = nd(u.MaterialExpressionConstant3Vector, -800, -240, constant=u.LinearColor(0.24, 0.115, 0.058, 1.0))
rgh_out = nd(u.MaterialExpressionConstant, -800, 0, r=0.44)
met_out = nd(u.MaterialExpressionConstant, -800, 140, r=0.86)

uv = nd(u.MaterialExpressionTextureCoordinate, -1100, -440)
cm = nd(u.MaterialExpressionComponentMask, -920, -440, r=False, g=True, b=False, a=False)
wire(uv, "", cm, "")
sub = nd(u.MaterialExpressionSubtract, -740, -440)
wire(cm, "", sub, "A"); wire(nd(u.MaterialExpressionConstant, -900, -500, r=0.81), "", sub, "B")
mul = nd(u.MaterialExpressionMultiply, -580, -440)
wire(sub, "", mul, "A"); wire(nd(u.MaterialExpressionConstant, -740, -500, r=18.0), "", mul, "B")
tip_mask = nd(u.MaterialExpressionSaturate, -420, -440)
wire(mul, "", tip_mask, "")

c_tip = nd(u.MaterialExpressionConstant3Vector, -800, -340, constant=u.LinearColor(0.026, 0.058, 0.024, 1.0))
bc_tip = nd(u.MaterialExpressionLinearInterpolate, -260, -260)
wire(bc_out, "", bc_tip, "A"); wire(c_tip, "", bc_tip, "B"); wire(tip_mask, "", bc_tip, "Alpha")

m_tip = nd(u.MaterialExpressionLinearInterpolate, -260, 140)
wire(met_out, "", m_tip, "A"); wire(nd(u.MaterialExpressionConstant, -460, 200, r=0.14), "", m_tip, "B"); wire(tip_mask, "", m_tip, "Alpha")

r_tip = nd(u.MaterialExpressionLinearInterpolate, -260, 20)
wire(rgh_out, "", r_tip, "A"); wire(nd(u.MaterialExpressionConstant, -460, 80, r=0.58), "", r_tip, "B"); wire(tip_mask, "", r_tip, "Alpha")

c_d = nd(u.MaterialExpressionMultiply, -120, -280)
wire(bc_tip, "", c_d, "A"); wire(nd(u.MaterialExpressionConstant, -280, -340, r=0.68), "", c_d, "B")
bc_w = nd(u.MaterialExpressionLinearInterpolate, 40, -260)
wire(bc_tip, "", bc_w, "A"); wire(c_d, "", bc_w, "B"); wire(w_param, "", bc_w, "Alpha")

r_w = nd(u.MaterialExpressionLinearInterpolate, 40, 0)
wire(r_tip, "", r_w, "A"); wire(nd(u.MaterialExpressionConstant, -160, 60, r=0.15), "", r_w, "B"); wire(w_param, "", r_w, "Alpha")

plug(bc_w, "BASE_COLOR"); plug(r_w, "ROUGHNESS"); plug(m_tip, "METALLIC")
M.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
M.set_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING)
M.set_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
m.set_editor_property("used_with_skeletal_mesh", True)
m.set_editor_property("used_with_static_lighting", True)
m.set_editor_property("used_with_instanced_static_meshes", True)
M.layout_material_expressions(m)
M.recompile_material(m)
assert E.save_loaded_asset(m, False)
u.log("BELT_COPPER_POLISH_OK")
