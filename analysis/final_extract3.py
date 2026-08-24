# -*- coding: utf-8 -*-
"""最终版完整提取 - 布局已全部破解:
- Command 基类: itemId@32(4B) + indent@36(4B)，其余字段 NonSerialized
- Else/EndIf: 40B (仅基类)
- CallBlock: 52B = 40 + ifStruct(pos 4B? + 3 PPtr?) 不对: 40+12=52 → targetBlock PPtr@40
- InvisibleChoice: 56B = 40 + ifStruct? + rule + targetBlock
- ConfigSpecialEnd: 56-60B
- PlayerChoice: itemId@32 indent@36 text@40(str) targetBlock PPtr + ...
- If: itemId@32 indent@36 ifStruct(pos@40 4B + ifCmd@endIfCmd@elseCommand PPtr) + anyOrAll + conditions[]...
- Block: nodePosition@32(16B) + blockColor@48(16B) + ?@64(8B) + blockName@72(str) + ...
- Variable: scope@32(4B) + key@36(str) + startValue...
"""
import struct, json
from collections import Counter, defaultdict
import UnityPy

ANA = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"
with open(f"{ANA}\\script_map.json", encoding="utf-8") as f:
    smap = {int(k): v for k, v in json.load(f).items()}

BASE = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"
FILES = {
    "resources.assets": f"{BASE}\\resources.assets",
    "sharedassets0.assets": f"{BASE}\\sharedassets0.assets",
}

VAR_CLASSES = {"BooleanVariable", "StringVariable", "IntegerVariable", "FloatVariable"}

def read_str_at(raw, off, max_len=500):
    if off + 4 > len(raw):
        return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > max_len or off + 4 + n > len(raw):
        return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
        return s, off + 4 + n + ((4 - n % 4) % 4)
    except Exception:
        return None

def read_pptr(raw, off):
    if off + 12 > len(raw):
        return None
    fid = struct.unpack("<i", raw[off:off+4])[0]
    pid = struct.unpack("<q", raw[off+4:off+12])[0]
    return (fid, pid), off + 12

# 收集全部
raw_objs = []
for fname, path in FILES.items():
    env = UnityPy.load(path)
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 40:
            continue
        sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
        info = smap.get(sc_pid)
        if not info:
            continue
        raw_objs.append((fname, obj.path_id, info[2], info[0], raw))

block_ids = {pid for _, pid, cls, _, _ in raw_objs if cls == "Block"}

blocks, variables = {}, {}
choices, ifs, elses, endifs, setvars = [], [], [], [], []
callblocks, invisibles, specialends, messages = [], [], [], []

for fname, pid, cls, asm, raw in raw_objs:
    itemId = struct.unpack("<i", raw[32:36])[0]
    indent = struct.unpack("<i", raw[36:40])[0]
    base = {"pid": pid, "file": fname, "itemId": itemId, "indent": indent}

    if cls == "Block":
        r = read_str_at(raw, 72, 200)
        name = r[0] if r else f"<{pid}>"
        # helpText 在 blockName 后 + commandList
        blocks[pid] = {"name": name, "file": fname}
    elif cls in VAR_CLASSES:
        r = read_str_at(raw, 36, 200)
        variables[pid] = {"cls": cls, "key": r[0] if r else None, "file": fname}
    elif cls == "PlayerChoice":
        r = read_str_at(raw, 40, 300)
        if r:
            text, off = r
            tb = read_pptr(raw, off)
            choices.append({**base, "text": text,
                            "targetBlock": tb[0][1] if tb else 0})
    elif cls == "If":
        # ifStruct: pos@40(4B enum) + ifCommand PPtr@44 + endIfCommand PPtr@56 + elseCommand PPtr@68
        # 82 = 40+4+12*3+2? 需验证。先用宽松提取: anyOrAll@? + conditions count + variable refs
        rec = {**base, "vars": [], "values": []}
        # 扫描全部字符串和变量 PPtr
        strings, pptrs = [], []
        i = 40
        while i < len(raw) - 4:
            r = read_str_at(raw, i, 100)
            if r and r[0].strip("\x00").strip() and len(r[0].strip()) >= 2:
                strings.append(r[0])
            i += 4
        i = 40
        while i + 12 <= len(raw):
            fid = struct.unpack("<i", raw[i:i+4])[0]
            v = struct.unpack("<q", raw[i+4:i+12])[0]
            if fid == 0 and v in variables:
                pptrs.append(v)
            i += 4
        rec["strings"] = strings[:20]
        rec["var_refs"] = pptrs[:10]
        # conditions count 在头部区域: 扫描 40..132 找小整数
        head = raw[40:132]
        rec["count_hint"] = struct.unpack("<i", raw[44:48])[0] if len(raw) >= 48 else 0
        ifs.append(rec)
    elif cls == "Else":
        elses.append(base)
    elif cls == "EndIf":
        endifs.append(base)
    elif cls == "CallBlock":
        tb = read_pptr(raw, 40)
        callblocks.append({**base, "targetBlock": tb[0][1] if tb else 0})
    elif cls == "InvisibleChoice":
        # rule(enum 4B)@40 + targetBlock PPtr@44
        rule = struct.unpack("<i", raw[40:44])[0] if len(raw) >= 44 else None
        tb = read_pptr(raw, 44)
        invisibles.append({**base, "rule": rule, "targetBlock": tb[0][1] if tb else 0})
    elif cls == "ConfigSpecialEnd":
        # setCanTrigger(bool)@40? + o2RunOutFlowchartName(str)@44?
        rec = {**base}
        r = read_str_at(raw, 40, 100)
        if r:
            rec["name"] = r[0]
        else:
            rec["flag"] = raw[40] if len(raw) > 40 else None
        specialends.append(rec)
    elif cls == "SetVariable":
        strings, pptrs = [], []
        i = 40
        while i < len(raw) - 4:
            r = read_str_at(raw, i, 100)
            if r and r[0].strip("\x00").strip() and len(r[0].strip()) >= 1:
                strings.append(r[0])
            i += 4
        i = 40
        while i + 12 <= len(raw):
            fid = struct.unpack("<i", raw[i:i+4])[0]
            v = struct.unpack("<q", raw[i+4:i+12])[0]
            if fid == 0 and v in variables:
                pptrs.append(v)
            i += 4
        setvars.append({**base, "strings": strings[:10], "var_refs": pptrs[:5]})
    elif cls == "AliyaMessage":
        r = read_str_at(raw, 40, 300)
        if r:
            messages.append({**base, "text": r[0][:100]})

print(f"Block={len(blocks)} Var={len(variables)} Choice={len(choices)} If={len(ifs)} "
      f"Else={len(elses)} EndIf={len(endifs)} CallBlock={len(callblocks)} "
      f"Invisible={len(invisibles)} SpecEnd={len(specialends)} SetVar={len(setvars)} Msg={len(messages)}")

# 关联分析
choice_linked = sum(1 for c in choices if c["targetBlock"] in blocks)
call_linked = sum(1 for c in callblocks if c["targetBlock"] in blocks)
inv_linked = sum(1 for c in invisibles if c["targetBlock"] in blocks)
print(f"跳转关联: Choice {choice_linked}/{len(choices)}, CallBlock {call_linked}/{len(callblocks)}, Invisible {inv_linked}/{len(invisibles)}")

# If 条件中的变量引用解析率
if_with_var = sum(1 for i in ifs if i["var_refs"])
print(f"If 引用已知变量: {if_with_var}/{len(ifs)}")

# 变量 key 统计
keys = Counter(v["key"] for v in variables.values())
print("\n变量 key Top20:", keys.most_common(20))

# 条件变量名（If strings 中的有意义值）
print("\n=== If 条件值样本 ===")
for i in ifs:
    if i["strings"] and len(i["strings"][0]) > 1 and i["strings"][0] != "\x00":
        print(f"  pid={i['pid']} itemId={i['itemId']} strings={i['strings'][:6]} var_refs={[variables[v]['key'] for v in i['var_refs']]}")

out = {
    "stats": {"blocks": len(blocks), "variables": len(variables),
              "choices": len(choices), "ifs": len(ifs), "elses": len(elses),
              "endifs": len(endifs), "callblocks": len(callblocks),
              "invisibles": len(invisibles), "specialends": len(specialends),
              "setvars": len(setvars), "messages": len(messages)},
    "blocks": {str(k): v for k, v in blocks.items()},
    "variables": {str(k): v for k, v in variables.items()},
    "choices": choices, "ifs": ifs, "elses": elses, "endifs": endifs,
    "callblocks": callblocks, "invisibles": invisibles,
    "specialends": specialends, "setvars": setvars,
}
with open(f"{ANA}\\story_graph.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\n已保存 story_graph.json")
