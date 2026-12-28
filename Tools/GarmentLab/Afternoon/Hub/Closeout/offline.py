"""Use production R3 packet sizes for the native capacity/clock checks. No game or network session."""
import json,struct,zlib,hashlib,sys
from pathlib import Path
root=Path(__file__).resolve().parents[5]
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
plugin=root/'Plugins/AfternoonTraveler'
data=(plugin/'Resources/TideR3.bin').read_bytes()
assert data==(root/'SourceAssets/Afternoon/Tideline/R3/Fx/TideR3.bin').read_bytes()
payload=zlib.decompress(data[16:])
assert struct.unpack('<4sIII',data[:16])==(b'TIDE',3,169,len(payload))
counts=[];n=0
for k in range(169):
    length,=struct.unpack_from('<I',payload,n)
    assert 0<=length<=48000 and length%3==0
    counts.append(length)
    n+=16+10*length
assert n==len(payload)
counts[-1]=0 # F168 is the terminal pose. Water is already released.
caps=[]
while len(caps)<len(counts):
    first=len(caps)
    end=first+1
    while end<len(counts):
        seq=counts[first:end+1]
        if max(seq)*100>min(seq)*106:break
        end+=1
    caps.extend([max(counts[first:end])]*(end-first))
creates=sum(c>0 and (i==0 or c!=caps[i-1]) for i,c in enumerate(caps))
active=sum(c>0 for c in counts)
def cpp(arr):return ','.join(map(str,arr))
header=(plugin/'Source/AfternoonTraveler/Private/AfternoonTideTiming.h').as_posix()
body=f"""#include "{header}"
using namespace AfternoonTideTiming;
constexpr int Sizes[]={{ {cpp(counts)} }};
constexpr int Expected[]={{ {cpp(caps)} }};
"""+"""
constexpr bool WaterTest(){
    int plan[End+1]{};
    Plan(Sizes,plan);
    for(int i=0;i<=End;++i){
        if(plan[i]!=Expected[i] || plan[i]<Sizes[i] || plan[i]%3!=0 || plan[i]*100>Sizes[i]*106)return false;
    }
    return true;
}
static_assert(WaterTest());
static_assert(Sample(37.2,37.45,-1)==-1); // scheduled start
static_assert(Sample(37.45,37.45,-1)==0);
static_assert(Sample(38.25,37.45,-1)==48); // delayed first packet
static_assert(Sample(38.22,37.45,48)==48); // negative correction
static_assert(Sample(39.35,37.45,48)==114); // skip forward after a stall
static_assert(Sample(40.25,37.45,114)==168);
static_assert(Sample(35844.1,37.45,-1)==168); // joined after the effect
static_assert(Sample(41.35,41.25,-1)==6); // fresh clock after coalesced restart
constexpr bool Rates(int fps){
    int k=-1;
    for(int i=0;i<fps*4;++i){
        int next=Sample(379.+double(i)/fps,379.,k);
        if(next<k || next>End)return false;
        k=next;
    }
    return k==End;
}
static_assert(Rates(20) && Rates(30) && Rates(60) && Rates(120) && Rates(144));
"""
(out/'TimingCheck.cpp').write_text(body,encoding='utf8')
book=root/'Content/ColdSteelData/AfternoonNotebook'
entries=root/'SourceAssets/AfternoonNotebook/Entries'
pages=list(book.glob('*.json'))
assert (book/'front.png').is_file()
initial=entries.parent/'20261226-R1'
source=list((initial/'Pages').glob('*.json'))+list(entries.glob('*.json'))
assert {f.name for f in pages}=={f.name for f in source}
for key,art in [('front','Cover'),('20261226-01-choice','Coffee'),('20261226-02-blue','Afternoon'),('20261226-03-dragon','WhiteDragon')]:
    assert (book/(key+'.png')).read_bytes()==(initial/'Artwork'/(art+'.png')).read_bytes(),key
for f in source+list(entries.glob('*.png')):
    if f.suffix.lower() in ('.png','.json'):assert f.read_bytes()==(book/f.name).read_bytes(),f
for f in pages:
    t=json.loads(f.read_text(encoding='utf-8-sig'))
    def units(s):return len(s.encode('utf-16-le'))//2
    assert len(t['date'])==10 and 0<units(t['title'])<=10 and 0<len(t['lines'])<=14 and len(t['margin'])<=6
    assert all(units(x)<=15 and '\n' not in x and '\r' not in x for x in t['lines']+t['margin'])
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
report=dict(pages=len(pages),images=len(list(book.glob('*.png'))),stream_bytes=len(data),expanded_bytes=n,stream_sha256=hashlib.sha256(data).hexdigest(),
     authored_frames=len(counts),active_frames=active,near_full_playback_section_creates=creates,updates=active-creates,
     logical_vertices=sum(counts),submitted_vertices=sum(caps),padding_percent=round((sum(caps)/sum(counts)-1)*100,3),
     peak=max(caps),runtime_tested=False,network_tested=False,gpu_sampled=False,
     note='Estimated submissions from one 60Hz uninterrupted near pass. Terminal frame not submitted. Not measured frame time.',
     files={f.name:sha(f) for f in (plugin/'Source/AfternoonTraveler/Private').glob('Afternoon*.*')})
(out/'offline.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print({k:v for k,v in report.items() if k!='files'})
