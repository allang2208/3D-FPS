"""Run from FPSGAME root with a new batch name. No UE, production writes or archive inputs."""
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LIB / 'BASE'))
from stage import Stage, BASE, BODY, TOOL, require, sha, emit, read


def make(stage):
    donor = stage.base()
    for source in stage.sources:
        if source.parent == BODY / 'TexturesUE':
            stage.take(source, stage.two/'TexturesUE'/source.name)
    stage.take(TOOL, stage.inputs/TOOL.name)
    script = (stage.inputs/TOOL.name).read_text(encoding='utf8')
    # The original author handles every tier, with isolated roots and a high-tier seam calibration.
    for key, path in [('SRC_V1_DIR', donor), ('RAW_AI_DIR', stage.inputs/'NotUsed'),
                      ('OUT_ROOT', stage.two)]:
        script, count = re.subn('^'+key+r' = Path\(r".*?"\)$',
                                key + ' = Path(r"' + path.as_posix() + '")', script, flags=re.M)
        require(count == 1, key)
    previous = 'bpy.ops.wm.open_mainfile(filepath=str(SRC_V1_DIR / src_blend))'
    require(script.count(previous) == 1, 'Unexpected donor instruction')
    script = script.replace(previous, previous[:-1]+', load_ui=False, use_scripts=False)')
    stage.take(LIB/'BODY/high_bevel.json', stage.two/'high_bevel.json')
    for old, new in [
            ('def main():', (LIB/'BODY/bevel.py').read_text(encoding='utf8')+'\n\ndef main():'),
            ('                joined.data.calc_loop_triangles()',
             '                if tier_name == "High": pin_high_bevel(joined, part, lod_i)\n'
             '                joined.data.calc_loop_triangles()')]:
        require(script.count(old)==1, old)
        script=script.replace(old,new)
    run = stage.two / TOOL.name
    run.write_text(script, encoding='utf8')
    stage.generate('body', run)
    require(len(list(stage.two.glob('*.blend'))) == 5, 'Missing V2 master')
    status = stage.finish()
    status['generated'] = {p.relative_to(stage.job).as_posix():sha(p)
                           for p in (stage.one / 'author_bottles.py', run)}
    status['readAudit'] = {side:read(stage.job/(side+'-access.json')) for side in ('base', 'body')}
    status['donor'] = donor.relative_to(stage.job).as_posix()
    emit(stage.job/'authoring.json', status)


if __name__ == '__main__':
    require(len(sys.argv) == 3, 'rebuild.py trial|official batch-name')
    stage = Stage(sys.argv[1], sys.argv[2])
    make(stage)
    from compare import compare
    compare(stage.job)
