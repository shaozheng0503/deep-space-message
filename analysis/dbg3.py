import sys
sys.setrecursionlimit(60)
from build_typetree2 import Assembly, Layouter, DLLS
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)
print('building with limit=60...', flush=True)
try:
    root = lay.build_mono_nodes('Fungus.Block')
    print('OK', root is not None, flush=True)
except RecursionError:
    print('RecursionError confirmed!', flush=True)
