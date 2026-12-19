"""Publish the detail montage timing under the same stem as the MP4."""
from pathlib import Path
import runpy,json
t=Path(__file__).resolve().parent
job=t.parents[1]/'Work'/t.name
data=json.loads((job/'空仓换弹  ·  持枪手.json').read_text(encoding='utf8'))
(job/'G18_R2_Hands_Detail.json').write_text(json.dumps(data),encoding='utf8')
runpy.run_path(str(t/'publish.py'),run_name='__main__')
