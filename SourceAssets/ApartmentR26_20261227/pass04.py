from contact_legacy import *
from assembly import exchange
def apply(w,lookup):
    m=instance(load(out+'/Materials/M_A26_Brushed'),'MI_A26_Gym',{'Gain':1.08,'Micro':.98})
    parts=exchange(lookup,'Club',{'BenchWorks':'A25_BenchWorks','Selector':'A25_Selector','Exercise':'A24_Exercise','Weights':'AP_Gym_Weights','Flywheel':'A25_Flywheel','Stride':'A25_Stride'},lambda k:m if k=='Surface' else material(k))
    n=equipment(lookup)
    return dict(parts=parts,slots=n)
