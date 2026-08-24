# -*- coding: utf-8 -*-
"""模式扫描提取 If 条件数据：
- 头部 132B: m_GameObject/Enabled/m_Script/Name + Command 基类 + ifStruct + anyOrAll/conditions count
- 偏移 44 = conditions 数量（13 条件对象验证过）
- 每个 ConditionExpression ~608B 槽：内含 compareOperator(4B) + variable PPtr(12B) + 23个Data字段
- 字符串模式: len(4B) + ASCII/UTF8 字节 = 变量名 key（如 COSMOS/aliya/Kane）
- PPtr 模式: 12B (fileID i32 + pathID i64)，pathID 高 4B 为 0
"""
import struct, json, re
from collections import Counter

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\if_objects_raw.json", encoding="utf-8") as f:
    objs = json.load(f)

def read_str(raw, off):
    """读 aligned string，返回 (str, new_off) 或 None"""
    if off + 4 > len(raw):
        return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > 200 or off + 4 + n > len(raw):
        return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
    except Exception:
        return None
    if s and all(31 < ord(c) < 0x10000 for c in s):
        return s, off + 4 + n + ((4 - n % 4) % 4)
    return None

results = []
for o in objs:
    raw = bytes.fromhex(o["hex"])
    rec = {
        "file": o["file"], "path_id": o["path_id"], "size": o["size"],
        "itemId": struct.unpack("<i", raw[32:36])[0],
        "indent": struct.unpack("<i", raw[36:40])[0],
        "parent_block": struct.unpack("<q", raw[48+32:48+40])[0] if len(raw) > 88 else None,
    }
    # errorMessage string @40
    r = read_str(raw, 40)
    off = r[1] if r else 44
    # errorMessage 后: CommandIndex(4) IsExecuting(1+3pad) ExecutingIconTimer(4) ParentBlock PPtr(12)
    # 然后 AliyaCommand.ifStruct: pos? ifCommand/endIf/else PPtr + If 自身: anyOrAll(4) conditions(count+array) compareOperator(4) anyVar...
    # 通用策略：扫描全部字符串 + 全部 PPtr（fileID=0, pathID 在合法范围）
    strings = []
    pptrs = []
    i = 0
    while i < len(raw) - 4:
        r = read_str(raw, i)
        if r and r[0].strip():
            strings.append((i, r[0]))
        # PPtr: fileID=0 (i32) + pathID (i64) 非零且 < 10^7
        if i + 12 <= len(raw):
            fid = struct.unpack("<i", raw[i:i+4])[0]
            pid = struct.unpack("<q", raw[i+4:i+12])[0]
            if fid == 0 and 0 < pid < 10_000_000:
                pptrs.append((i, pid))
        i += 4
    rec["strings"] = strings
    rec["pptrs"] = pptrs[:40]
    # conditions 数量启发：头 132B 内最后一个非零 i32（除已知头字段）
    head_vals = struct.unpack("<33i", raw[0:132])
    rec["head_last_nonzero"] = [i for i, v in enumerate(head_vals) if v != 0][-6:]
    results.append(rec)

# 输出摘要
print(f"共 {len(results)} 个 If 对象")
print("\n=== 每个对象的字符串（变量名）与前几个 PPtr ===")
for rec in results:
    ss = [s for _, s in rec["strings"]]
    pp = [p for _, p in rec["pptrs"] if p != rec["path_id"]]
    print(f"pathID {rec['path_id']:6d} size={rec['size']:5d} itemId={rec['itemId']:4d} "
          f"strings={ss[:8]} pptrs={pp[:6]}")

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\if_extracted.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("\n已保存 if_extracted.json")
