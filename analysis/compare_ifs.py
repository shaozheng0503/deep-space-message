# -*- coding: utf-8 -*-
"""对比不同大小的 If 对象，找变长成分。
1604 基础大小；1616=+12(一个PPtr?); 2200=+596; 3428=+1824; 8248=+6644; 8856=+7252
假设：conditions 数组每个元素含变长 string + 固定部分。
"""
import json

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\if_objects_raw.json", encoding="utf-8") as f:
    objs = json.load(f)

# 按大小排序取样本
by_size = {}
for o in objs:
    by_size.setdefault(o["size"], []).append(o)

print("大小分布:")
for size in sorted(by_size):
    print(f"  {size}B x{len(by_size[size])}")

def dump(o, max_len=None, start=0):
    raw = bytes.fromhex(o["hex"])
    n = len(raw) if max_len is None else min(max_len, len(raw))
    print(f"\n=== pathID {o['path_id']} ({o['file']}) size={o['size']} ===")
    for off in range(start, n, 16):
        chunk = raw[off:off+16]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {off:5d}: {hx:<48} {asc}")

# 1) 一个标准 1604B 对象的完整 dump
dump(by_size[1604][0], 260)
print("  ... (后续仅显示非零行)")

# 2) 非零行 dump（1604B 对象完整）
o = by_size[1604][0]
raw = bytes.fromhex(o["hex"])
print(f"\n=== 1604B 对象 pathID {o['path_id']} 全部非零 16B 行 ===")
for off in range(0, len(raw), 16):
    chunk = raw[off:off+16]
    if any(chunk):
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {off:5d}: {hx:<48} {asc}")

# 3) 1616B 对象（+12）
o = by_size[1616][0]
raw = bytes.fromhex(o["hex"])
print(f"\n=== 1616B 对象 pathID {o['path_id']} 全部非零 16B 行 ===")
for off in range(0, len(raw), 16):
    chunk = raw[off:off+16]
    if any(chunk):
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {off:5d}: {hx:<48} {asc}")

# 4) 2200B 对象
for o in by_size[2200][:1]:
    raw = bytes.fromhex(o["hex"])
    print(f"\n=== 2200B 对象 pathID {o['path_id']} 全部非零 16B 行 ===")
    for off in range(0, len(raw), 16):
        chunk = raw[off:off+16]
        if any(chunk):
            hx = " ".join(f"{b:02x}" for b in chunk)
            asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            print(f"  {off:5d}: {hx:<48} {asc}")

# 5) 最大的 8856B 对象 - 看字符串
o = by_size[8856][0]
raw = bytes.fromhex(o["hex"])
print(f"\n=== 8856B 对象 pathID {o['path_id']} 全部非零 16B 行（前 200 行）===")
cnt = 0
for off in range(0, len(raw), 16):
    chunk = raw[off:off+16]
    if any(chunk):
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {off:5d}: {hx:<48} {asc}")
        cnt += 1
        if cnt >= 200:
            print("  ... 截断")
            break
