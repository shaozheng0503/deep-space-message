import sys
sys.setrecursionlimit(50)
import build_typetree2 as bt
from build_typetree2 import Assembly, Layouter, DLLS
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)
print('building with limit=50...', flush=True)
try:
    root = lay.build_mono_nodes('Fungus.Block')
    print('OK', root is not None, flush=True)
except RecursionError:
    print('RecursionError confirmed!', flush=True)
except BaseException as e:
    print('BASE:', type(e).__name__, str(e)[:100], flush=True)
