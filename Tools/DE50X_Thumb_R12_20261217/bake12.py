from base12 import *
import bake
shutil.copyfile(root12/'new.npz',root12/'empty.npz')
bake.work=root12
bake.channels('empty')
