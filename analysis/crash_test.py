import sys, os, struct
sys.path.insert(0, r"C:/Users/huangshaozheng/WorkBuddy/2026-08-23-19-57-29/analysis")
from build_typetree2 import Assembly, Layouter, DLLS
import UnityPy

GAME = r"H:/SteamLibrary/steamapps/common/Aliya/Aliya_Data"
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)

gg = UnityPy.load(os.path.join(GAME, "globalgamemanagers.assets"))
script_map = {}
for obj in gg.objects:
    if obj.type.name == 'MonoScript':
        d = obj.read()
        ns = d.m_Namespace or ''
        full = (ns + '.' + d.m_ClassName).lstrip('.') if ns else d.m_ClassName
        script_map[obj.path_id] = (ns, d.m_ClassName, full)

env = UnityPy.load(os.path.join(GAME, "resources.assets"))
objs = list(env.objects)

def get_nodes(class_name, cache={}):
    if class_name in cache:
        return cache[class_name]
    root = lay.build_mono_nodes(class_name)
    node_list = None
    if root is not None:
        out = []
        def walk(n):
            out.append({'m_Level': n['m_Level'], 'm_Type': n['m_Type'], 'm_Name': n['m_Name'],
                        'm_ByteSize': 0, 'm_Version': 0})
            for c in n.get('m_Children', []):
                walk(c)
        walk(root)
        node_list = out
    cache[class_name] = node_list
    return node_list

targets = {'Block', 'Flowchart', 'If', 'Else', 'EndIf', 'PlayerChoice', 'AliyaMessage',
           'CallBlock', 'CallFlowchart', 'DefaultChoice', 'InvisibleChoice', 'SetVariable',
           'WaitTime', 'ConfigSpecialEnd', 'SetHeartRate', 'StringVariable', 'BooleanVariable',
           'CallDailyPart', 'EndMark', 'GetAchievement', 'DynamicWaitTime', 'WaitCondition',
           'PlayerInput', 'ChangeBGMusic', 'RestartGame', 'ExitDailyInsert', 'ConfigPlayerSkip'}

# 逐类测试，找到崩溃的类
tested = {}
for i, obj in enumerate(objs):
    if obj.type.name != 'MonoBehaviour':
        continue
    try:
        raw = obj.get_raw_data()
    except Exception:
        continue
    if len(raw) < 32:
        continue
    sc_file, sc_path = struct.unpack('<iq', raw[16:28])
    cls = script_map.get(sc_path)
    if not cls:
        continue
    ns, short, full = cls
    if short not in targets:
        continue
    if short in tested and tested[short] > 3:
        continue
    nodes = get_nodes(full)
    if nodes is None:
        continue
    print(f"TEST {short} path_id={obj.path_id}...", flush=True)
    try:
        data = obj.read_typetree(nodes=nodes, check_read=False)
        print(f"  OK keys={list(data.keys())[:8]}", flush=True)
        tested[short] = tested.get(short, 0) + 1
    except Exception as e:
        print(f"  EXC {type(e).__name__}: {str(e)[:100]}", flush=True)
        tested[short] = tested.get(short, 0) + 1
print("ALL DONE")
