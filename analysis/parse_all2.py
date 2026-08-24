# -*- coding: utf-8 -*-
"""解析全部剧情 MonoBehaviour（带逐对象保护 + 子进程隔离测试）"""
import sys, os, json, struct, collections
sys.path.insert(0, r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis")
from build_typetree2 import Assembly, Layouter, DLLS
import UnityPy

GAME = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"

def main():
    print("加载程序集...", flush=True)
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
    print("resources.assets 加载完成", flush=True)

    node_cache = {}
    def get_nodes(class_name):
        if class_name in node_cache:
            return node_cache[class_name]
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
        node_cache[class_name] = node_list
        return node_list

    targets = {'Block', 'Flowchart', 'If', 'Else', 'EndIf', 'PlayerChoice', 'AliyaMessage',
               'CallBlock', 'CallFlowchart', 'DefaultChoice', 'InvisibleChoice', 'SetVariable',
               'WaitTime', 'ConfigSpecialEnd', 'SetHeartRate', 'StringVariable', 'BooleanVariable',
               'CallDailyPart', 'EndMark', 'GetAchievement', 'DynamicWaitTime', 'WaitCondition',
               'PlayerInput', 'ChangeBGMusic', 'RestartGame', 'ExitDailyInsert', 'ConfigPlayerSkip'}

    results = []
    errors = collections.Counter()
    ok_count = 0
    objs = list(env.objects)
    print(f"总对象数: {len(objs)}", flush=True)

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
        nodes = get_nodes(full)
        if nodes is None:
            errors[f'no_layout:{short}'] += 1
            continue
        try:
            data = obj.read_typetree(nodes=nodes, check_read=False)
            if isinstance(data, dict):
                data['_class'] = short
                data['_ns'] = ns
                data['_path_id'] = obj.path_id
                results.append(data)
                ok_count += 1
            else:
                errors[f'not_dict:{short}'] += 1
        except Exception as e:
            errors[f'{short}:{type(e).__name__}'] += 1
        if i % 1000 == 0:
            print(f"  进度 {i}/{len(objs)}, 已解析 {ok_count}", flush=True)

    print(f'\n解析成功 {ok_count}')
    print('错误分布:', dict(errors.most_common(15)))

    with open(os.path.join(OUT, 'monobehavior_dump.json'), 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False)
    print('saved monobehavior_dump.json,', len(results), 'objects', flush=True)

    blocks = [r for r in results if r['_class'] == 'Block']
    print('\nBlock 总数:', len(blocks))
    for b in blocks[:10]:
        print(' ', repr(b.get('blockName', '')), '| itemId:', b.get('itemId', ''))

if __name__ == '__main__':
    main()
