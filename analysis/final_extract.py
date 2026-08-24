# -*- coding: utf-8 -*-
"""最终批量提取：PlayerChoice / Block / Variable / Else / EndIf / ConfigSpecialEnd
统一模式：头32B + Command基类(itemId@32, indent@36, errorMessage@40, cmdIndex@44, ParentBlock@56)
"""
import struct, json
from collections import Counter, defaultdict
import UnityPy

with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\script_map.json", encoding="utf-8") as f:
    smap = {int(k): v for k, v in json.load(f).items()}

BASE = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
FILES = {
    "resources.assets": f"{BASE}\\resources.assets",
    "sharedassets0.assets": f"{BASE}\\sharedassets0.assets",
}

TARGET_CLASSES = {"PlayerChoice", "Block", "BooleanVariable", "StringVariable",
                  "IntegerVariable", "FloatVariable", "Else", "EndIf",
                  "ConfigSpecialEnd", "InvisibleChoice", "CallBlock", "Flowchart",
                  "SetVariable", "AliyaMessage"}

def read_str(raw, off):
    if off + 4 > len(raw):
        return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > 256 or off + 4 + n > len(raw):
        return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
    except Exception:
        return None
    if s and all(31 < ord(c) < 0x10000 for c in s):
        return s, off + 4 + n + ((4 - n % 4) % 4)
    return None

def scan_strings_pptrs(raw, limit_off=None):
    """扫描全部合法字符串和 PPtr(0, pid) 模式"""
    strings, pptrs = [], []
    end = len(raw) if limit_off is None else limit_off
    i = 28  # 跳过头部
    while i < end - 4:
        r = read_str(raw, i)
        if r and r[0].strip() and len(r[0].strip()) >= 1:
            strings.append((i, r[0]))
        if i + 12 <= len(raw):
            fid = struct.unpack("<i", raw[i:i+4])[0]
            pid = struct.unpack("<q", raw[i+4:i+12])[0]
            if fid == 0 and 0 < pid < 10_000_000:
                pptrs.append((i, pid))
        i += 4
    return strings, pptrs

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
        if cls != "Flowchart":  # Command 基类字段
            item["itemId"] = struct.unpack("<i", raw[32:36])[0]
            item["parentBlock"] = struct.unpack("<q", raw[60:68])[0]
        strings, pptrs = scan_strings_pptrs(raw)
        item["strings"] = [s for _, s in strings][:30]
        item["pptr_offsets"] = [(o, p) for o, p in pptrs][:40]
        out[cls].append(item)

print("=== 提取统计 ===")
for cls, c in counts.most_common():
    print(f"  {cls}: {c}")

# ---- 变量表 ----
print("\n=== 变量表 (BooleanVariable / StringVariable / IntegerVariable / FloatVariable) ===")
variables = []
for cls in ("BooleanVariable", "StringVariable", "IntegerVariable", "FloatVariable"):
    for item in out.get(cls, []):
        raw_key = item["strings"][0] if item["strings"] else None
        variables.append({"cls": cls, "path_id": item["path_id"], "key": raw_key,
                          "file": item["file"], "size": item["size"], "strings": item["strings"]})
for v in variables[:200]:
    print(f"  {v['cls']:<16} pid={v['path_id']:<6} key={v['key]'] if False else v['key']}")

# ---- PlayerChoice 结构 ----
print("\n=== PlayerChoice 样本（前 15 个）===")
for item in out.get("PlayerChoice", [])[:15]:
    print(f"  pid={item['path_id']:<6} itemId={item['itemId']:<4} block={item['parentBlock']:<6} "
          f"strings={item['strings'][:6]} pptrs={[p for _,p in item['pptr_offsets']][:8]}")

# ---- Block ----
print("\n=== Block 样本（前 10 个）===")
for item in out.get("Block", [])[:10]:
    print(f"  pid={item['path_id']:<6} itemId={item['itemId']:<4} strings={item['strings'][:5]} "
          f"pptrs={[p for _,p in item['pptr_offsets']][:6]}")

# ---- Else / EndIf / ConfigSpecialEnd / InvisibleChoice ----
for cls in ("Else", "EndIf", "ConfigSpecialEnd", "InvisibleChoice"):
    print(f"\n=== {cls} 样本（前 8 个）===")
    for item in out.get(cls, [])[:8]:
        print(f"  pid={item['path_id']:<6} itemId={item['itemId']:<4} block={item['parentBlock']:<6} "
              f"strings={item['strings'][:4]} pptrs={[p for _,p in item['pptr_offsets']][:6]}")

# 保存
with open(r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\final_extract.json", "w", encoding="utf-8") as f:
    json.dump({k: v for k, v in out.items()}, f, ensure_ascii=False, indent=1)
print("\n已保存 final_extract.json")
