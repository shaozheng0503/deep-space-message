import sys
sys.path.insert(0, r"C:/Users/huangshaozheng/WorkBuddy/2026-08-23-19-57-29/analysis")
from build_typetree2 import Assembly, Layouter, DLLS
import UnityPy, os, struct, json, collections
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)
print("STEP1 ok")
gg = UnityPy.load(os.path.join(r"H:/SteamLibrary/steamapps/common/Aliya/Aliya_Data", "globalgamemanagers.assets"))
print("STEP2 ok")
env = UnityPy.load(os.path.join(r"H:/SteamLibrary/steamapps/common/Aliya/Aliya_Data", "resources.assets"))
print("STEP3 ok")
