"""Evaluate the four active RSH foregrip fields against the exact production limits and UI polarity."""
from inventory import *
def supported_rules(data):
    src=(SRC/'Weapons/GunsmithSystem.cpp').read_text('utf-8-sig')
    dual=(SRC/'Weapons/PistolDualEquipment.cpp').read_text('utf-8-sig')
    block=src.split('if(bUnsupportedForegrip&&D==RSH12WeaponAssets::Definition&&Pair.Key==TEXT("underbarrel"))',1)[1].split('}',1)[0]
    rule={f:(fn,float(v))for f,fn,v in re.findall(r'A\.(\w+)=FMath::(Min|Max)\(([\d.]+),A\.\1\)',block)}
    mapping={k:f for f,k in re.findall(r'A\.(\w+)=Num\(T,TEXT\("(\w+)"\)',src)}
    names={'ads_percent':'开镜耗时','recoil_mult':'后坐力','hip_spread_mult':'腰射散布','stability_mult':'枪械稳定性'}
    check('H.Stats=G->Calculate(H.Item.Definition,Parts,!bTwoHandedLone)'in dual and
          'if(!Main||!Off||Model->ActiveProductionTool()||!ColdSteelInventory::IsDualPistol(*Off))'in src and
          'return Dual&&(Item.InstanceId==Main->InstanceId||Item.InstanceId==Off->InstanceId)'in src,'single-hand condition changed')
    results={}
    for key,opt in data['options'].items():
        if not key.startswith('HG06/underbarrel/'):continue
        fields=opt['option']['stats'];ui=opt['option']['effects']
        check(len(fields)==len(ui),key)
        actual={}
        for field,raw in fields.items():
            f=mapping[field];fn,neutral=rule[f]
            check('+='+'A.'+f+';'in src or '*='+'A.'+f+';'in src,field)
            got=(min if fn=='Min'else max)(neutral,raw)
            hint=next(x for x in ui if x['text'].startswith(names[field]+' '))
            delta=float(re.search(r'([+-]?\d+(?:\.\d+)?)%',hint['text'])[1])/100
            check(abs(raw-neutral-delta)<1e-8 and abs(got-(raw if hint['benefit']<0 else neutral))<1e-8,(field,raw,got,hint))
            actual[field]=dict(withSupport=raw,withoutSupport=got,neutral=neutral,operation=fn,effect=hint)
        cases={}
        for pair in opt['orderedCases']:
            row=data['pairAudit'][pair]
            for tag in row['handContracts']:
                if not tag.startswith('HG06_'):continue
                gated=tag.split('_',1)[1] in ('pair_l','pair_r','off')
                for group in row['slotChecks']:
                    cid=pair+'/'+tag+'/'+str(group['mainSlot'])
                    cases[cid]='withoutSupport' if gated else 'withSupport'
        check(len(cases)==48 and Counter(cases.values())=={'withoutSupport':34,'withSupport':14},(key,Counter(cases.values())))
        results[key]=dict(conditions=cases,fields=actual,method='Static expression replay from GunsmithSystem.cpp. The server classifies a lone left pistol as independent for reload and shot validation. None of these five options has interval, capacity, reload, range or speed modifiers.')
    check(len(results)==5,'roster changed')
    return results
if __name__=='__main__':
    v=supported_rules(load(TEMP/'matrix.json'))
    print([(k,[n for n,x in r['fields'].items()if x['withoutSupport']!=x['neutral']])for k,r in v.items()])
