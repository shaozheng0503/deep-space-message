# -*- coding: utf-8 -*-
"""跨文件定位 CustomCommand.If 对象（正确读取 m_Script PPtr @16:28）"""
import struct, json
from collections import Counter
import UnityPy

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\script_map.json", encoding="utf-8") as f:
    smap = json.load(f)

BASE = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
FILES = [
    ("resources.assets", f"{BASE}\\resources.assets"),
    ("sharedassets0.assets", f"{BASE}\\sharedassets0.assets"),
    ("globalgamemanagers.assets", f"{BASE}\\globalgamemanagers.assets"),
]

if_pids = {int(pid) for pid, v in smap.items() if v[2] == "If"}
print(f"If 脚本 path_id 集合: {if_pids}")

all_ifs = []
for fname, path in FILES:
    try:
        env = UnityPy.load(path)
    except Exception as e:
        print(f"{fname}: 加载失败 {e}")
        continue
    cnt = Counter()
    for obj in env.objects:
        if obj.type.name == "MonoBehaviour":
            try:
                raw = obj.get_raw_data()
            except Exception:
                continue
            sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
            if sc_pid in if_pids:
                asm, ns, cls = smap.get(str(sc_pid), ["?", "?", "?"])
                cnt[(sc_pid, asm, ns, cls, len(raw))] += 1
                all_ifs.append((fname, obj.path_id, sc_pid, asm, ns, cls, raw))
    print(f"\n{fname} 中 If 类对象分布:")
    for (sc_pid, asm, ns, cls, size), c in cnt.most_common():
        print(f"  {asm}/{ns}.{cls} (script_pid={sc_pid}) size={size}: {c} 个")

print(f"\n合计 If 对象: {len(all_ifs)}")

# 按大小分组
by_size = Counter((e[6].__len__(), e[5]) for e in all_ifs)
print("\n按大小分布:", dict(by_size))

# 保存所有 If 原始数据供后续分析
out = []
for fname, pid, sc_pid, asm, ns, cls, raw in all_ifs:
    out.append({
        "file": fname, "path_id": pid, "script_pid": sc_pid,
        "assembly": asm, "namespace": ns, "class": cls,
        "size": len(raw),
        "hex": raw.hex(),
    })
with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\if_objects_raw.json", "w", encoding="utf-8") as f:
    json.dump(out, f)
print(f"\n已保存 {len(out)} 个 If 对象原始 hex 到 if_objects_raw.json")
