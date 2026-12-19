from focus import *
from solve import corrected
v=focus[:3]+[('inspect',156,.51,.40,.39),('inspect_empty',124,.51,.40,.39),('inspect',140,.52,.4,.39)]+focus[6:]
def shoot(name):
    sheet(v,name+'.jpg',corrected,3,465,330,1536)
if __name__=='__main__':shoot(sys.argv[1])
