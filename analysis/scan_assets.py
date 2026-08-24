# -*- coding: utf-8 -*-
"""扫描 Aliya 游戏的 Unity 资源文件，统计对象类型并抽取 Fungus/MonoBehaviour 数据"""
import UnityPy
import json, os, sys, collections

GAME = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"

files = [
    "resources.assets",
    "sharedassets0.assets",
    "globalgamemanagers.assets",
]

os.makedirs(OUT, exist_ok=True)

for fname in files:
    path = os.path.join(GAME, fname)
    if not os.path.exists(path):
        print(f"[skip] {fname} not found")
        continue
    env = UnityPy.load(path)
    counter = collections.Counter()
    mono_samples = collections.defaultdict(list)  # script name -> path_ids
    for obj in env.objects:
        t = obj.type.name
        counter[t] += 1
        if t == "MonoBehaviour":
            try:
                data = obj.read()
                # 尝试获取关联脚本的名称
                script_name = None
                if data and getattr(data, "m_Script", None):
                    try:
                        script_name = data.m_Script.read().m_ClassName
                    except Exception:
                        script_name = None
                if script_name:
                    mono_samples[script_name].append(obj.path_id)
            except Exception:
                mono_samples["<unreadable>"].append(obj.path_id)
    print(f"\n===== {fname} =====")
    for t, c in counter.most_common(30):
        print(f"  {t}: {c}")
    print("  -- MonoBehaviour by script --")
    for name, pids in sorted(mono_samples.items(), key=lambda x: -len(x[1]))[:40]:
        print(f"  {name}: {len(pids)}")

    with open(os.path.join(OUT, f"mono_scripts_{fname}.json"), "w", encoding="utf-8") as f:
        json.dump({k: v[:20] for k, v in mono_samples.items()}, f, ensure_ascii=False, indent=1)
print("\nDONE")
