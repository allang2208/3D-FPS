"""Update the RoseLine body only, leaving adjacent options and plan unlocks intact."""
from pathlib import Path
import json
tool=Path(__file__).resolve().parent
path=tool.parents[2]/'Content/ColdSteelData/gunsmith.json'
original=path.read_bytes()
data=original.decode('utf-8')
index=data.index('"id": "ash12_roseline_system"')
start=data.rindex('{',0,index)
row,end=json.JSONDecoder().raw_decode(data,start)
row.update(json.loads((tool/'roseline.json').read_text(encoding='utf-8')))
nl='\r\n' if '\r\n' in data else '\n'
value=json.dumps(row,indent=2,ensure_ascii=False).replace('\n',nl+' '*10)
# raw_decode(data, start) returns an absolute end offset in data.
updated=data[:start]+value+data[end:]
json.loads(updated)
if path.read_bytes()!=original:raise RuntimeError('The catalog changed while preparing the update.')
if updated!=data:path.write_bytes(updated.encode('utf-8'))
print(path)
