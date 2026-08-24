import sys
sys.setrecursionlimit(150)
print('limit=150', flush=True)
from build_typetree2 import Assembly, Layouter, DLLS
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)
print('building...', flush=True)
try:
    root = lay.build_mono_nodes('Fungus.Block')
    print('OK', root is not None, flush=True)
except RecursionError:
    print('RecursionError!', flush=True)
except BaseException as e:
    print('OTHER:', type(e).__name__, flush=True)
