from kit import *
import importlib,traceback,time
def apply(w,lookup):
    import finishes,assembly
    for attempt in range(4):
        try:
            surfaces=finishes.build()
            placed=assembly.install(lookup,'Threshold')
            return dict(pack=surfaces,placed=placed)
        except Exception as error:
            stamp=sha(r/'finishes.py')+sha(r/'assembly.py')
            write(base/'pass02'/('issue_%d.json'%attempt),{'error':traceback.format_exc()})
            print('AP25 IMPORT waiting on source',str(error)[:290],flush=True)
            for sec in range(180):
                time.sleep(2.)
                if sha(r/'finishes.py')+sha(r/'assembly.py')!=stamp:break
            else:raise
            importlib.invalidate_caches();importlib.reload(finishes);importlib.reload(assembly)
    raise RuntimeError('Unresolved material authoring failure')
