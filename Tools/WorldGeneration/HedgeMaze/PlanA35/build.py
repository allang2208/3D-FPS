from pathlib import Path
here=Path(__file__).resolve().parent
for module in ("craft","pavilion","metalwork"):
    p=here/(module+".py")
    exec(compile(p.read_text(encoding='utf8'),str(p),'exec'),globals())
pavilion()
for tier in range(3):
    basket(tier)
    candelabrum(tier)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"MoonCourt35.blend"),compress=True)
(out/"kit.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
