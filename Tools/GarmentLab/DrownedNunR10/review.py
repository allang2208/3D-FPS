from pathlib import Path
import json, os
w=Path(os.environ['DN_WORK'])
events=json.loads((w/'Author'/'ReleaseEvents.json').read_text())['events']
page=Path(__file__).with_name("Index.html").read_text(encoding='utf8')
(w/'Review'/'Index.html').write_text(page.replace('/*EVENTS*/',json.dumps(events)),encoding='utf8')
