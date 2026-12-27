from finishes import *
from assembly import exchange
def apply(w,lookup):
    library=build()
    return dict(library=library,models=exchange(lookup,'Rain',{'CanePair':'A25_Umbrellas'}))
