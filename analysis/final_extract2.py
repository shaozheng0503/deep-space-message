# -*- coding: utf-8 -*-
"""修正版批量提取：
- ParentBlock 位置 @56:68（Command: itemId@32 indent@36 errorMessage@40~44 cmdIndex@44 IsExecuting@48
  iconTimer@52 ParentBlock PPtr@56:68）
  实际布局再验证：Command 字段序 = itemId(4) indent(4) errorMessage(str) CommandIndex(4) IsExecuting(1+3pad)
  ExecutingIconTimer(4) ParentBlock(PPtr 12B)
  errorMessage 为空串时 str len=0 只占 4B → off 40..44, cmdIndex@44, IsExecuting@48, timer@52, ParentBlock@56
- 若 errorMessage 非空则 ParentBlock 后移
- 变量/Else/EndIf 未找到：检查这些脚本是否在 smap（可能名字不同）
"""
import struct, json
from collections import Counter, defaultdict
import UnityPy

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\script_map.json", encoding="utf-8") as f:
    smap = {int(k): v for k, v in json.load(f).items()}

# 检查变量类和其他类在 smap 中的实际名字
var_like = [(pid, v) for pid, v in smap.items() if "Variable" in v[2] or v[2] in ("Else", "EndIf", "ConfigSpecialEnd", "InvisibleChoice", "CallBlock", "SetVariable")]
print("=== script_map 中变量/Else/EndIf 相关脚本 ===")
for pid, v in sorted(var_like):
    print(f"  {pid}: {v[0]}/{v[1]}.{v[2]}")

BASE = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
FILES = {
    "resources.assets": f"{BASE}\\resources.assets",
    "sharedassets0.assets": f"{BASE}\\sharedassets0.assets",
}

TARGET_CLASSES = {"PlayerChoice", "Block", "BooleanVariable", "StringVariable",
                  "IntegerVariable", "FloatVariable", "Else", "EndIf",
                  "ConfigSpecialEnd", "InvisibleChoice", "CallBlock", "Flowchart",
                  "SetVariable", "AliyaMessage", "If", "Variable"}

def read_str(raw, off):
    if off + 4 > len(raw):
        return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > 300 or off + 4 + n > len(raw):
        return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
    except Exception:
        return None
    if s and all(31 < ord(c) < 0x10000 for c in s):
        return s, off + 4 + n + ((4 - n % 4) % 4)
    return None

def parse_command_header(raw):
    """返回 dict: itemId, indent, errorMessage, cmdIndex, parentBlock, end_off"""
    itemId = struct.unpack("<i", raw[32:36])[0]
    indent = struct.unpack("<i", raw[36:40])[0]
    r = read_str(raw, 40)
    if r is None:
        return None
    errmsg, off = r
    cmdIndex = struct.unpack("<i", raw[off:off+4])[0]
    is_exec = raw[off+4]
    timer = struct.unpack("<f", raw[off+8:off+12])[0]
    pblock = struct.unpack("<q", raw[off+16:off+24])[0]
    return {
        "itemId": itemId, "indent": indent, "errorMessage": errmsg,
        "cmdIndex": cmdIndex, "isExecuting": is_exec, "iconTimer": round(timer, 2),
        "parentBlock": pblock, "body_off": off + 24,
    }

out = defaultdict(list)
counts = Counter()

for fname, path in FILES.items():
    env = UnityPy.load(path)
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 68:
            continue
        sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
        info = smap.get(sc_pid)
        if not info:
            continue
        asm, ns, cls = info
        if cls not in TARGET_CLASSES:
            continue
        counts[cls] += 1
        item = {"file": fname, "path_id": obj.path_id, "cls": cls, "size": len(raw)}
        if cls in ("Block", "Flowchart", "Variable", "BooleanVariable", "StringVariable",
                   "IntegerVariable", "FloatVariable"):
            pass  # 不解析 Command 头
        else:
            h = parse_command_header(raw)
            if h:
                item.update(h)
        # 字符串扫描（全对象）
        strings = []
        i = 28
        while i < len(raw) - 4:
            r = read_str(raw, i)
            if r and r[0].strip():
                strings.append((i, r[0]))
            i += 4
        item["strings"] = [(o, s) for o, s in strings][:40]
        # PPtr 扫描
        pptrs = []
        i = 28
        while i + 12 <= len(raw):
            fid = struct.unpack("<i", raw[i:i+4])[0]
            pid = struct.unpack("<q", raw[i+4:i+12])[0]
            if fid == 0 and 0 < pid < 10_000_000:
                pptrs.append((i, pid))
            i += 4
        item["pptrs"] = pptrs[:50]
        out[cls].append(item)

print("\n=== 提取统计 ===")
for cls, c in counts.most_common():
    print(f"  {cls}: {c}")

print("\n=== ParentBlock 验证（应为 Block path_id，即几十~几千的稳定值）===")
for item in out.get("PlayerChoice", [])[:8]:
    print(f"  pid={item['path_id']} itemId={item.get('itemId')} parentBlock={item.get('parentBlock')} err={item.get('errorMessage')!r} body_off={item.get('body_off')}")

print("\n=== 变量表 ===")
for cls in ("BooleanVariable", "StringVariable", "IntegerVariable", "FloatVariable", "Variable"):
    for item in out.get(cls, [])[:50]:
        print(f"  {cls:<16} pid={item['path_id']:<6} size={item['size']:<5} strings={[s for _,s in item['strings']][:5]}")

print("\n=== Else / EndIf 样本 ===")
for cls in ("Else", "EndIf", "ConfigSpecialEnd", "InvisibleChoice", "CallBlock", "SetVariable"):
    print(f"  --- {cls} ({len(out.get(cls, []))}) ---")
    for item in out.get(cls, [])[:6]:
        print(f"    pid={item['path_id']:<6} itemId={item.get('itemId')} block={item.get('parentBlock')} "
              f"strings={[s for _,s in item['strings']][:4]} pptrs={[p for _,p in item['pptrs']][:6]}")

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\final_extract2.json", "w", encoding="utf-8") as f:
    json.dump({k: v for k, v in out.items()}, f, ensure_ascii=False, indent=1)
print("\n已保存 final_extract2.json")
