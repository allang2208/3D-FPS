from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
def run_waist():
    jobs=read(root/'jobs.json')
    for i,row in enumerate([r for r in jobs if r['kind']=='belt']):
        check(row)
        if i%3==2:gc.collect();u.GuardPoseLibrary.free_batch()
        if i%10==0:save(root/'inventory.json',dict(assets={key(ref):dict(ref=ref,sha256=q['sha256'])for ref,q in saved.items()}))
    save(root/'inventory.json',dict(assets={key(ref):dict(ref=ref,sha256=q['sha256'])for ref,q in saved.items()}))
run_waist()
# Capture in the same process as an early diagnostic. The final re-open pass uses a clean engine.
