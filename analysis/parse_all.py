# -*- coding: utf-8 -*-
"""用 DLL 反推的 TypeTree 解析全部 MonoBehaviour，导出剧情结构 JSON"""
import UnityPy, json, os, struct, sys
sys.path.insert(0, r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis")
from build_typetree2 import Assembly, Layouter, DLLS

GAME = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"

print("加载程序集...")
asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)

gg = UnityPy.load(os.path.join(GAME, "globalgamemanagers.assets"))
script_map = {}
for obj in gg.objects:
    if obj.type.name == 'MonoScript':
        d = obj.read()
        # 统一命名空间前缀: Fungus.Block / CustomCommand.If 等
        ns = d.m_Namespace or ''
        full = (ns + '.' + d.m_ClassName).lstrip('.') if ns else d.m_ClassName
        script_map[obj.path_id] = (d.m_AssemblyName, ns, d.m_ClassName, full)

env = UnityPy.load(os.path.join(GAME, "resources.assets"))

# 类名 -> 节点缓存
node_cache = {}
def get_nodes(class_name):
    if class_name in node_cache:
        return node_cache[class_name]
    root = lay.build_mono_nodes(class_name)
    if root is None:
        node_cache[class_name] = None
        return None
    # 转换为节点列表
    node_list = flatten(root)
    node_cache[class_name] = node_list
    return node_list

def flatten(root):
    """递归转列表（TypeTreeNode.from_list 格式）"""
    out = []
    def walk(n, level):
        item = {'m_Level': n['m_Level'], 'm_Type': n['m_Type'], 'm_Name': n['m_Name'],
                'm_ByteSize': 0, 'm_Version': 0}
        out.append(item)
        for c in n.get('m_Children', []):
            walk(c, level + 1)
    walk(root, 0)
    return out

results = []
errors = collections.Counter() if False else {}
import collections
errors = collections.Counter()
ok_count = 0
fail_count = 0

for obj in env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    raw = obj.get_raw_data()
    if len(raw) < 32:
        continue
    sc_file, sc_path = struct.unpack('<iq', raw[16:28])
    cls = script_map.get(sc_path) if sc_file == 0 else script_map.get(sc_path)
    if not cls:
        continue
    class_name = cls[3]  # 带命名空间全名
    short = cls[2]        # 短名
    # 只解析剧情相关类（用短名匹配）
    targets = {'Block', 'Flowchart', 'If', 'Else', 'EndIf', 'PlayerChoice', 'AliyaMessage',
               'CallBlock', 'CallFlowchart', 'DefaultChoice', 'InvisibleChoice', 'SetVariable',
               'WaitTime', 'ConfigSpecialEnd', 'SetHeartRate', 'StringVariable', 'BooleanVariable',
               'CallDailyPart', 'EndMark', 'GetAchievement', 'DynamicWaitTime', 'WaitCondition',
               'PlayerInput', 'ChangeBGMusic', 'RestartGame', 'ExitDailyInsert', 'ConfigPlayerSkip'}
    if short not in targets:
        continue
    nodes = get_nodes(class_name)
    if nodes is None:
        errors[f'no_layout:{class_name}'] += 1
        continue
    try:
        data = obj.read_typetree(nodes=nodes, check_read=False)
        if isinstance(data, dict):
            data['_class'] = short
            data['_full_class'] = class_name
            data['_path_id'] = obj.path_id
            data['_script_ref'] = {'file': sc_file, 'path': sc_path}
            results.append(data)
            ok_count += 1
        else:
            errors[f'not_dict:{class_name}'] += 1
    except Exception as e:
        errors[f'{short}:{type(e).__name__}'] += 1
        fail_count += 1

print(f'解析成功 {ok_count}, 失败 {fail_count}')
print('错误分布:', dict(errors.most_common(10)))

with open(os.path.join(OUT, 'monobehavior_dump.json'), 'w', encoding='utf-8') as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print('saved monobehavior_dump.json,', len(results), 'objects')

# 快速统计 Block 名称
blocks = [r for r in results if r['_class'] == 'Block']
print('\nBlock 总数:', len(blocks))
for b in blocks[:15]:
    print(' ', b.get('blockName', ''), '| itemId:', b.get('itemId', ''))
