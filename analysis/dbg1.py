# -*- coding: utf-8 -*-
import sys, traceback
sys.path.insert(0, r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis")
try:
    from build_typetree2 import Assembly, Layouter, DLLS
    asms = {}
    for k, v in DLLS.items():
        asms[k] = Assembly(v)
    lay = Layouter(asms)
    root = lay.build_mono_nodes('Fungus.Block')
    print('Block built:', root is not None)
    def count(n):
        return 1 + sum(count(c) for c in n.get('m_Children', []))
    if root:
        print('nodes:', count(root))
except BaseException as e:
    traceback.print_exc()
    sys.exit(1)
