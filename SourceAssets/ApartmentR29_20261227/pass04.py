from kit import *
import importlib,tenancy
importlib.reload(tenancy)
def apply(w,lookup):
    return dict(corner=tenancy.tune(lookup),shadows=tenancy.shade(lookup))
def after_load(w):
    from measure import survey
    survey(w,base/'pass04/scope.json')
