# -*- coding: utf-8 -*-
"""解析 MonoBehaviour：建立 script PPtr -> 类名映射，统计各类对象数量"""
import UnityPy, json, os, struct, collections

GAME = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"

# 1. globalgamemanagers.assets 的 MonoScript: path_id -> (assembly, namespace, class)
gg = UnityPy.load(os.path.join(GAME, "globalgamemanagers.assets"))
script_map = {}
for obj in gg.objects:
    if obj.type.name == 'MonoScript':
        d = obj.read()
        script_map[obj.path_id] = (d.m_AssemblyName, d.m_Namespace, d.m_ClassName)
print('globalgamemanagers scripts:', len(script_map))

# 2. resources.assets 的外部引用
env = UnityPy.load(os.path.join(GAME, "resources.assets"))
print('externals:', [e.path for e in env.file.externals])

# 3. 解析所有 MonoBehaviour 头部（正确对齐: GO PPtr 12B, Enabled 1B+3pad, Script PPtr 12B, Name string）
stats = collections.Counter()
name_samples = {}
for obj in env.objects:
    if obj.type.name != 'MonoBehavior' and obj.type.name != 'MonoBehaviour':
        continue
    raw = obj.get_raw_data()
    if len(raw) < 28:
        stats['<too_short>'] += 1
        continue
    go_file, go_path = struct.unpack('<iq', raw[0:12])
    enabled = raw[12]
    sc_file, sc_path = struct.unpack('<iq', raw[16:28])
    namelen = struct.unpack('<i', raw[28:32])[0]
    off = 32
    name = raw[off:off+namelen].decode('utf-8', 'replace') if 0 < namelen < 200 else ''
    # script 在 external file 里 (sc_file>0) 或同文件
    cls = None
    if sc_file == 0:
        cls = script_map.get(sc_path)
    else:
        # external index sc_file-1 -> globalgamemanagers.assets
        cls = script_map.get(sc_path)
    key = cls[2] if cls else f'<unknown file={sc_file} path={sc_path}>'
    stats[key] += 1
    if key not in name_samples:
        name_samples[key] = (obj.path_id, name)

print('\n=== resources.assets MonoBehaviour 类分布 ===')
for k, v in stats.most_common(40):
    pid, nm = name_samples.get(k, (0, ''))
    print(f'{v:6d}  {k}  (sample name={nm!r})')

# 保存 script map
with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\script_map.json", "w", encoding="utf-8") as f:
    json.dump({str(k): v for k, v in script_map.items()}, f, ensure_ascii=False, indent=1)
print('\nsaved script_map.json')
