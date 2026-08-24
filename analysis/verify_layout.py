# -*- coding: utf-8 -*-
"""验证假设：If 命令尾部 1472B = 23 个 Data 字段 x 64B 固定大小。
AnyVariableData 的 Data 字段（BaseVariableData 派生）不是内联展开，
而是带 64B 固定槽位（可能含 12B 对象头占位 + padding）。
"""
import struct, json, sys

ASSETS = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\sharedassets0.assets"

import UnityPy

env = UnityPy.load(ASSETS)
targets = []
for obj in env.objects:
    if obj.type.name == "MonoBehaviour":
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) == 1604:
            targets.append((obj.path_id, raw))

print(f"If候选对象数: {len(targets)}")

# 读取 script_map 找 CustomCommand.If 确认类名
with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\script_map.json", encoding="utf-8") as f:
    smap = json.load(f)
# 结构: {path_id(str): [assembly, namespace, className]}
if_cls = {int(pid): tuple(v) for pid, v in smap.items() if v[2] == "If" and "CustomCommand" in (v[1] or "")}
print(f"script_map 中 CustomCommand.If MonoScript path_id: {list(if_cls.keys())[:5]}")

# 真正的 If 对象：头部 script PPtr m_PathID 应命中 if_cls
if_objs = []
for pid, raw in targets:
    sc_pid = struct.unpack("<q", raw[24:32])[0]
    if sc_pid in if_cls:
        if_objs.append((pid, raw))
print(f"确认为 CustomCommand.If 的对象数: {len(if_objs)}")

# 逐对象分析尾部 1604-132=1472 字节，按 64B 分槽
print("\n=== 尾部数据按 64B 槽位分析（前 6 个对象）===")
for pid, raw in if_objs[:6]:
    print(f"\n--- pathID {pid} ---")
    body = raw[132:]
    assert len(body) == 1472
    for i in range(23):
        slot = body[i*64:(i+1)*64]
        nz = [(j, b) for j, b in enumerate(slot) if b != 0]
        if nz:
            print(f"  slot{i:2d} @{132+i*64}: {len(nz)} 非零字节 {nz[:8]}")
        else:
            print(f"  slot{i:2d} @{132+i*64}: 全零")

# 统计所有对象每个槽位的非零情况
print("\n=== 全部对象槽位非零率统计 ===")
slot_activity = [0]*23
for pid, raw in if_objs:
    body = raw[132:]
    for i in range(23):
        slot = body[i*64:(i+1)*64]
        if any(slot):
            slot_activity[i] += 1
total = len(if_objs)
for i, cnt in enumerate(slot_activity):
    print(f"  slot{i:2d}: {cnt}/{total} 对象有非零数据")

# 头部 132B 详细 dump（第一个对象）
print("\n=== 头部 132 字节 hex dump ===")
pid, raw = if_objs[0]
for off in range(0, 132, 16):
    chunk = raw[off:off+16]
    hx = " ".join(f"{b:02x}" for b in chunk)
    asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
    print(f"  {off:4d}: {hx:<48} {asc}")

# 假设槽内结构：12B 对象头(PPtr file+pathID 仿 Unity 对象引用) + 52B?
# 或：data 字段是 BaseVariableData 派生类，含静态字段区
# 先看非零槽的字节分布模式
print("\n=== 非零槽详细模式（跨对象对比 slot 内偏移）===")
from collections import Counter
slot_positions = [Counter() for _ in range(23)]
for pid, raw in if_objs:
    body = raw[132:]
    for i in range(23):
        slot = body[i*64:(i+1)*64]
        for j, b in enumerate(slot):
            if b:
                slot_positions[i][j] += 1
for i, ctr in enumerate(slot_positions):
    if ctr:
        common = {hex(j): c for j, c in sorted(ctr.items()) if c >= max(2, total//4)}
        print(f"  slot{i:2d} 常见非零位置: {common}")
