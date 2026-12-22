"""Build interactive Index.html review player + Files.json provenance manifests + Tools README.md."""
from pathlib import Path
import hashlib
import json
import os
import shutil

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master"

ART_ROOT = Path(os.environ.get("FPS_WEAPON_ART_ROOT", "F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons")) / HERE.name
REVIEW_OUT = Path(os.environ.get("FPS_WEAPON_REVIEW_ROOT", "F:/FPSGAMEData/ArtReviews/Weapons")) / HERE.name
ART_ROOT.mkdir(parents=True, exist_ok=True)
REVIEW_OUT.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def main():
    meta = json.loads((REVIEW_OUT / "ReviewMeta.json").read_text(encoding="utf8"))
    tl = meta["timeline"]
    slow_marks = meta["slow_marks"]
    src = json.loads((WORK / "source.json").read_text(encoding="utf8"))
    bvh = json.loads((WORK / "qa_mesh_audit.json").read_text(encoding="utf8"))

    # Copy Timeline.json, SoundEvents.json, source.json, qa_mesh_audit.json, and Recipe scripts to Production dir
    recipe_dir = ART_ROOT / "Recipe"
    recipe_dir.mkdir(parents=True, exist_ok=True)
    for pyf in sorted(HERE.glob("*.py")):
        shutil.copy2(pyf, recipe_dir / pyf.name)
    for jf in [MASTER / "Timeline.json", MASTER / "SoundEvents.json", WORK / "source.json", WORK / "qa_mesh_audit.json"]:
        if jf.exists():
            shutil.copy2(jf, ART_ROOT / jf.name)

    # Interactive HTML review player (1.0x / 0.5x / Side-by-Side + Chapter Jump + Frame Step)
    chapters_js = json.dumps(
        [dict(zh=m["zh"], en=m["en"], t=round(m["start"] / 60.0, 3), end=round(m["end"] / 60.0, 3), f=m["start"]) for m in tl["marks"]],
        ensure_ascii=False,
    )
    slow_js = json.dumps(slow_marks, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>双持 1911 (MW2019 R6 重定向 · Nightjar 1911 + V9) 审片页</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #0a1017; color: #e8eef4; font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
  .wrap {{ max-width: 1640px; margin: 0 auto; padding: 18px 20px 36px; }}
  .top {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; border-bottom: 1px solid #243344; padding-bottom: 12px; margin-bottom: 14px; }}
  h1 {{ margin: 0; font-size: 20px; letter-spacing: 0.5px; color: #f3f7fa; }}
  .sub {{ font-size: 13px; color: #8fa4b8; margin-top: 4px; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  button {{ background: #152130; color: #cfe0ee; border: 1px solid #2c4054; border-radius: 6px; padding: 8px 14px; cursor: pointer; font-size: 13px; font-family: inherit; }}
  button:hover {{ background: #1e3145; border-color: #4f789a; }}
  button.active {{ background: #214a54; border-color: #6bd8cc; color: #ffffff; font-weight: 600; }}
  .player {{ background: #060a0f; border: 1px solid #243344; border-radius: 8px; overflow: hidden; }}
  video {{ width: 100%; display: block; max-height: 76vh; background: #000; }}
  .controls {{ display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: #0f1823; border-top: 1px solid #203040; flex-wrap: wrap; font-size: 13px; color: #a7bacb; }}
  .chapters {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; margin-top: 14px; }}
  .ch {{ text-align: left; padding: 8px 10px; background: #101925; border: 1px solid #223244; border-radius: 6px; cursor: pointer; }}
  .ch:hover {{ border-color: #6bd8cc; background: #162434; }}
  .ch .t {{ font-size: 13px; color: #edf4f8; font-weight: 600; }}
  .ch .m {{ font-size: 11px; color: #849bb0; margin-top: 2px; font-family: Consolas, monospace; }}
  .stills {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 10px; margin-top: 18px; }}
  .stills img {{ width: 100%; border-radius: 6px; border: 1px solid #243344; display: block; }}
  .sec {{ margin-top: 20px; font-size: 14px; color: #9ec0d8; font-weight: 600; letter-spacing: 0.4px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>双持 1911 基础全套动作 · MW2019 R6 直接重定向（Nightjar 1911 + V9 手部）</h1>
      <div class="sub">源：GMA 3258297368 / c_akimbo_m1911.mdl (MDL v49) · 24 条动作 · 60 Hz · 48 kHz 原包机械声 + Nightjar 枪声 · Blender BVHTree 跨网格相交 0/12</div>
    </div>
    <div class="tabs">
      <button id="btn1x" class="active" onclick="switchMode('1x')">1.0x 原速全套 (41.5s)</button>
      <button id="btn05x" onclick="switchMode('05x')">0.5x 慢放精查 (30fps 原样本)</button>
      <button id="btnCmp" onclick="switchMode('cmp')">左右原版同步对照</button>
    </div>
  </div>
  <div class="player">
    <video id="vid" controls playsinline preload="metadata" src="Dual1911_MW19_FullSet_1x.mp4"></video>
    <div class="controls">
      <button onclick="step(-1)">← 上一帧</button>
      <button onclick="step(1)">下一帧 →</button>
      <button id="btnLoop" onclick="toggleLoop()">单段循环：关 (L)</button>
      <span>快捷键：<b>←/→</b> 逐帧 · <b>Space</b> 播放/暂停 · <b>L</b> 循环当前段</span>
      <span id="tc" style="margin-left:auto;font-family:Consolas,monospace;color:#dbe4ec;">00:00.00</span>
    </div>
  </div>
  <div class="sec" id="chTitle">全套动作章节（点击直达）</div>
  <div class="chapters" id="chapters"></div>
  <div class="sec">高清关键审片静帧</div>
  <div class="stills">
    <a href="Still_00_Compare_Rack.jpg" target="_blank"><img src="Still_00_Compare_Rack.jpg" alt="原版对照-首次拔枪拉套筒"></a>
    <a href="Still_00_Compare_Inspect.jpg" target="_blank"><img src="Still_00_Compare_Inspect.jpg" alt="原版对照-双持检视"></a>
    <a href="Still_01_DrawFirst_Rack.jpg" target="_blank"><img src="Still_01_DrawFirst_Rack.jpg" alt="首次拔枪拉套筒"></a>
    <a href="Still_03_Fire_Salvo.jpg" target="_blank"><img src="Still_03_Fire_Salvo.jpg" alt="双枪齐射"></a>
    <a href="Still_04_ReloadEmpty_Drop.jpg" target="_blank"><img src="Still_04_ReloadEmpty_Drop.jpg" alt="空仓换弹甩匣"></a>
    <a href="Still_06_Inspect.jpg" target="_blank"><img src="Still_06_Inspect.jpg" alt="双持检视"></a>
    <a href="Still_07_Index_R2_Closeup.jpg" target="_blank"><img src="Still_07_Index_R2_Closeup.jpg" alt="R2 食指零扭转定骨长特写"></a>
  </div>
</div>
<script>
const CHAPTERS = {chapters_js};
const SLOW = {slow_js};
const vid = document.getElementById('vid');
const chBox = document.getElementById('chapters');
let mode = '1x', loopSeg = null, loopOn = false;

function renderChapters() {{
  chBox.innerHTML = '';
  if (mode === '1x') {{
    document.getElementById('chTitle').textContent = '1.0x 全套动作章节（23 段，点击直达）';
    CHAPTERS.forEach((c, i) => {{
      const b = document.createElement('div');
      b.className = 'ch';
      b.innerHTML = `<div class="t">${{String(i+1).padStart(2,'0')}} · ${{c.zh}}</div><div class="m">${{c.t.toFixed(2)}}s – ${{c.end.toFixed(2)}}s · ${{c.en}}</div>`;
      b.onclick = () => {{ loopSeg = [c.t, c.end]; vid.currentTime = c.t; vid.play(); }};
      chBox.appendChild(b);
    }});
  }} else if (mode === '05x') {{
    document.getElementById('chTitle').textContent = '0.5x 慢放重点段（点击直达）';
    SLOW.forEach((c, i) => {{
      const nextT = i + 1 < SLOW.length ? SLOW[i+1].slow_t : vid.duration || 999;
      const b = document.createElement('div');
      b.className = 'ch';
      b.innerHTML = `<div class="t">0${{i+1}} · ${{c.title}}</div><div class="m">0.5x 起点 ${{c.slow_t.toFixed(2)}}s · 源帧 ${{c.lo}}..${{c.hi}}</div>`;
      b.onclick = () => {{ loopSeg = [c.slow_t, nextT]; vid.currentTime = c.slow_t; vid.play(); }};
      chBox.appendChild(b);
    }});
  }} else {{
    document.getElementById('chTitle').textContent = '左右原版同步对照（左：MW2019 原包 MDL，右：Nightjar 1911 + V9 重定向）';
  }}
}}

function switchMode(m) {{
  mode = m; loopSeg = null;
  ['btn1x','btn05x','btnCmp'].forEach(id => document.getElementById(id).classList.remove('active'));
  if (m === '1x') {{ vid.src = 'Dual1911_MW19_FullSet_1x.mp4'; document.getElementById('btn1x').classList.add('active'); }}
  if (m === '05x') {{ vid.src = 'Dual1911_MW19_SlowMo_05x.mp4'; document.getElementById('btn05x').classList.add('active'); }}
  if (m === 'cmp') {{ vid.src = 'Dual1911_MW19_SideBySide_Compare.mp4'; document.getElementById('btnCmp').classList.add('active'); }}
  renderChapters();
}}
function step(dir) {{ vid.pause(); const dt = (mode === '05x') ? (1/30) : (1/60); vid.currentTime = Math.max(0, vid.currentTime + dir * dt); }}
function toggleLoop() {{ loopOn = !loopOn; document.getElementById('btnLoop').textContent = '单段循环：' + (loopOn ? '开 (L)' : '关 (L)'); }}
vid.addEventListener('timeupdate', () => {{
  document.getElementById('tc').textContent = vid.currentTime.toFixed(2) + 's';
  if (loopOn && loopSeg && vid.currentTime >= loopSeg[1] - 0.03) vid.currentTime = loopSeg[0];
}});
document.addEventListener('keydown', e => {{
  if (e.key === 'ArrowLeft') {{ e.preventDefault(); step(-1); }}
  if (e.key === 'ArrowRight') {{ e.preventDefault(); step(1); }}
  if (e.key === 'l' || e.key === 'L') toggleLoop();
  if (e.key === ' ') {{ e.preventDefault(); vid.paused ? vid.play() : vid.pause(); }}
}});
renderChapters();
</script>
</body>
</html>
"""
    (REVIEW_OUT / "Index.html").write_text(html, encoding="utf8")

    # Build Files.json manifests for both ArtProduction and ArtReviews
    for label, folder in [("ArtProduction", ART_ROOT), ("ArtReviews", REVIEW_OUT)]:
        items = []
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name != "Files.json":
                items.append(dict(path=str(p.relative_to(folder)).replace("\\", "/"), bytes=p.stat().st_size, sha256=sha256_file(p)))
        manifest = dict(
            batch="Dual1911_MW19_20261220",
            role=label,
            source_gma=src["gma_main"],
            source_mdl=src["mdl_path"],
            source_mdl_sha256=src["mdl_sha256"],
            target_gun="Nightjar N9 (ue_m1911, SK_N9_Manny)",
            target_hands="V9 Bare Hands (BareSkinV9M4_20261017)",
            runtime_integrated=False,
            files=items,
        )
        (folder / "Files.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")

    # Write concise Tools README.md
    readme = f"""# 双持 1911 基础全套动作 · MW2019 R6 重定向（Nightjar 1911 + V9 手部）

2026-12-20 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md)

## 审片与母版入口

- [交互式审片页](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Index.html)
- [1.0x 原速全套 60fps 视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_FullSet_1x.mp4)（`41.50 s`，23 段连贯演武，48 kHz 立体声）
- [0.5x 慢放精查视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_SlowMo_05x.mp4)（30 fps 逐 60 Hz 原样本零插值）
- [原版 MW2019 左右同步对照视频](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Dual1911_MW19_SideBySide_Compare.mp4)（同源时钟 / FOV 74 / 60 fps）
- [可编辑 Blender 5.1 母版（R2 食指解剖学零扭转定骨长精修）](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Dual1911_MW19_20261220/Master/Dual1911_MW19_V9_R2.blend)（含打包 4K PBR 贴图、Showcase 总轨 + 全部 24 条独立剪辑 Action、相机与 48 kHz 混音）
- [R2 食指 6 视角高清特写图](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Still_07_Index_R2_Closeup.jpg)
- [制作源清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Dual1911_MW19_20261220/Files.json) · [审片清单](F:/FPSGAMEData/ArtReviews/Weapons/Dual1911_MW19_20261220/Files.json)

## 来源与制作说明

- **源素材**：用户本地提供的 Steam Workshop `3258297368`（`[ARC9] Modern Warfare 2019`）中 `models/weapons/cod2019/c_akimbo_m1911.mdl`（MDL v49，`SHA-256: {src['mdl_sha256']}`，237 骨、56 动画描述、32 序列，零外部 `.ani`）与 `lua/weapons/arc9_cod2019_pi_m1911_akimbo.lua`。仅做离线制作与视频审验，未写入游戏正式 UE 资产与 C++ 代码。
- **目标模型**：项目 1911（Nightjar N9，`ue_m1911`）+ 用户认可的纯净开放姿态 V9 裸手（`BareSkinV9M4_20261017` / `NJ.raw`，移除原 `NJ.bind` 闭握预雕导致的食指 `2.22 cm` 偏移与 `NJ.grip` 继承的 `+14.1%` 拉伸及 `45.8°` 轴向扭转）。
- **重定向方法**：R6 直接骨骼重定向（比例 `S = 2.685`，枪身配准偏移 `(0, +1.55, +0.25) cm`）+ 严格十指零扭转解剖学求解器（沿用 `M4A1_MW19_GMod_20261217` R5–R8 与 `NightjarFingers_R4` 纪律：`100%` 固定 `NJ.rest` 骨长误差 `< 0.01%`、掌骨零扭转生理掌弓、MCP 无轴向自转双自由度、PIP/DIP 严格 1-DOF 单平面铰链防反折、纯平面关节旋转清隙零骨长拉伸），覆盖全部 24 条动作、源 `tag_camera` 旋转、枪械全可动部件与 `EventTable` 原包 MW2019 机械声。
- **读回体检**：重开 `.blend` 执行 Blender 5.1 BVHTree 三角面级碰撞审计（`qa_mesh_audit.json`），12/12 关键帧跨手/跨枪相交均为 `0`（`gun-gun = 0`, `hand-hand = 0`, `handR-gunL = 0`, `handL-gunR = 0`）。

## 重建顺序

在工程根依次执行：
1. `python Tools/Dual1911_MW19_20261220/ingest.py`
2. `python Tools/Dual1911_MW19_20261220/retarget.py`
3. `python Tools/Dual1911_MW19_20261220/audio.py`
4. `python Tools/Dual1911_MW19_20261220/pack_local.py`
5. `& "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --python-exit-code 1 --python Tools/Dual1911_MW19_20261220/build_blender_master.py`
6. `python Tools/Dual1911_MW19_20261220/render_review.py`
7. `python Tools/Dual1911_MW19_20261220/render_compare.py`
8. `python Tools/Dual1911_MW19_20261220/build_review_page.py`
"""
    (HERE / "README.md").write_text(readme, encoding="utf8")
    print(f"Built Index.html, README.md, and Files.json manifests in {REVIEW_OUT} & {ART_ROOT}")


if __name__ == "__main__":
    main()
