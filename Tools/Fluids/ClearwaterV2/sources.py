from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
for k,p in donors.items():
    if E.does_asset_exist(p):
        a=must(p);m=a.get_base_material()
        record(k,dict(path=m.get_path_name(),nodes=graph(m)))
        print('CW2 GRAPH',k,m.get_path_name())
print('CW2 FINISH')
