# -*- coding: utf-8 -*-
"""最终整合：提取全部剧情结构数据并建立关联
- Block: name + commandList
- PlayerChoice: text + targetBlock + parentBlock
- If: itemId + parentBlock + 条件变量名
- Variable: key + 类型 + path_id
- Else/EndIf: parentBlock + itemId
- SetVariable: 变量设置
输出 story_graph.json
"""
import struct, json
from collections import defaultdict, Counter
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

def read_str_at(raw, off):
    if off + 4 > len(raw):
        return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > 400 or off + 4 + n > len(raw):
        return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
        return s, off + 4 + n + ((4 - n % 4) % 4)
    except Exception:
        return None

def cmd_header(raw):
    """Command 基类: itemId@32, indent@36, text/err@40(str), 之后 cmdIndex 等"""
    itemId = struct.unpack("<i", raw[32:36])[0]
    indent = struct.unpack("<i", raw[36:40])[0]
    r = read_str_at(raw, 40)
    if r is None:
        return None
    text, off = r
    # off 处开始: 剩余 Command 基类字段（cmdIndex/isExec/timer/parentBlock PPtr 等共约 28-40B）
    # 经验: text 后 +4 cmdIndex, parentBlock 在 text 后某处。为稳妥用 PPtr 扫描在 off..off+64 找 parentBlock
    parent = None
    for delta in range(off, min(off + 64, len(raw) - 12), 4):
        fid = struct.unpack("<i", raw[delta:delta+4])[0]
        pid = struct.unpack("<q", raw[delta+4:delta+12])[0]
        if fid == 0 and pid in block_ids:  # 引用已知 Block
            parent = pid
            break
    return {"itemId": itemId, "indent": indent, "text": text, "body_off": off, "parentBlock": parent}

# 先收集所有对象的原始数据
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
        if len(raw) < 44:
            continue
        sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
        info = smap.get(sc_pid)
        if not info:
            continue
        asm, ns, cls = info
        raw_objs.append((fname, obj.path_id, cls, raw))

# 第一遍: 收集 Block path_id 与全部 Command path_id
block_ids = {pid for _, pid, cls, _ in raw_objs if cls == "Block"}
cmd_all_ids = {pid for _, pid, cls, _ in raw_objs
               if cls not in ("Block", "Flowchart") and cls in
               {"PlayerChoice", "If", "Else", "EndIf", "SetVariable", "AliyaMessage",
                "InvisibleChoice", "CallBlock", "ConfigSpecialEnd", "WaitTime",
                "CallDailyPart", "EndMark", "DefaultChoice", "ActivateEH", "ActivateEOG"}}
print(f"Block 对象: {len(block_ids)}, Command 对象: {len(cmd_all_ids)}")

# 第二遍: 解析
blocks = {}          # pid -> {name, commands}
variables = {}       # pid -> {cls, key}
choices = []         # PlayerChoice
ifs = []             # If
elses = []           # Else
endifs = []          # EndIf
setvars = []         # SetVariable
invisible = []       # InvisibleChoice
callblocks = []      # CallBlock
messages = []        # AliyaMessage
specialends = []     # ConfigSpecialEnd

def parse_block(raw, fname, pid):
    r = read_str_at(raw, 32)
    name = r[0] if r else f"<unnamed {pid}>"
    off = r[1] if r else 32
    cmds = []
    i = off
    while i + 12 <= len(raw):
        fid = struct.unpack("<i", raw[i:i+4])[0]
        cp = struct.unpack("<q", raw[i+4:i+12])[0]
        if fid == 0 and cp in cmd_all_ids:
            cmds.append(cp)
        i += 4
    return {"name": name, "file": fname, "size": len(raw), "commands": cmds}

for fname, pid, cls, raw in raw_objs:
    if cls == "Block":
        blocks[pid] = parse_block(raw, fname, pid)
    elif cls in VAR_CLASSES:
        # Variable: 头32 + scope(4) + key(str) + startValue...
        r = read_str_at(raw, 36)
        key = r[0] if r else None
        variables[pid] = {"cls": cls, "key": key, "file": fname}
    elif cls == "PlayerChoice":
        h = cmd_header(raw)
        if h:
            # targetBlock: text 后 +8 处 PPtr.pathID（经验证 1555/1555 成功）
            off = h["body_off"]
            tb = struct.unpack("<q", raw[off+4:off+12])[0] if off + 12 <= len(raw) else 0
            choices.append({"pid": pid, "file": fname, "text": h["text"], "itemId": h["itemId"],
                            "parentBlock": h["parentBlock"], "targetBlock": tb})
    elif cls == "If":
        h = cmd_header(raw)
        strings = []
        i = h["body_off"] if h else 44
        while i < len(raw) - 4:
            r = read_str_at(raw, i)
            if r and r[0].strip():
                strings.append(r[0])
            i += 4
        ifs.append({"pid": pid, "file": fname, "itemId": h["itemId"] if h else None,
                    "parentBlock": h["parentBlock"] if h else None, "strings": strings[:30]})
    elif cls in ("Else", "EndIf"):
        h = cmd_header(raw)
        (elses if cls == "Else" else endifs).append(
            {"pid": pid, "itemId": h["itemId"] if h else None,
             "parentBlock": h["parentBlock"] if h else None})
    elif cls == "SetVariable":
        h = cmd_header(raw)
        strings = []
        i = h["body_off"] if h else 44
        while i < len(raw) - 4:
            r = read_str_at(raw, i)
            if r and r[0].strip():
                strings.append(r[0])
            i += 4
        setvars.append({"pid": pid, "strings": strings[:20], "parentBlock": h["parentBlock"] if h else None})
    elif cls == "AliyaMessage":
        h = cmd_header(raw)
        if h:
            messages.append({"pid": pid, "itemId": h["itemId"], "text": h["text"][:80],
                             "parentBlock": h["parentBlock"]})

# cmd_all_ids 已在第一遍预计算，Block 解析完成

print(f"解析结果: Block={len(blocks)} Choice={len(choices)} If={len(ifs)} Else={len(elses)} "
      f"EndIf={len(endifs)} SetVar={len(setvars)} Var={len(variables)} Msg={len(messages)}")

# 关联统计
linked = sum(1 for c in choices if c["targetBlock"] in blocks)
print(f"Choice->Block 关联成功: {linked}/{len(choices)}")
in_block = sum(1 for c in choices if c["parentBlock"])
print(f"Choice 有 parentBlock: {in_block}/{len(choices)}")

# 变量 key 样本
print("\n=== 变量表样本 ===")
for pid, v in list(variables.items())[:40]:
    print(f"  {v['cls']:<16} pid={pid:<6} key={v['key']}")

# If 条件字符串样本
print("\n=== If 条件样本（含变量名的）===")
cnt = 0
for i in ifs:
    if i["strings"]:
        print(f"  pid={i['pid']} itemId={i['itemId']} strings={i['strings'][:6]}")
        cnt += 1
        if cnt >= 15: break

out = {
    "blocks": {str(k): v for k, v in blocks.items()},
    "variables": {str(k): v for k, v in variables.items()},
    "choices": choices, "ifs": ifs, "elses": elses, "endifs": endifs,
    "setvars": setvars, "messages": messages,
    "stats": {
        "blocks": len(blocks), "choices": len(choices), "ifs": len(ifs),
        "elses": len(elses), "endifs": len(endifs), "variables": len(variables),
        "messages": len(messages), "linked": linked,
    },
}
with open(f"{ANA}\\story_graph.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("\n已保存 story_graph.json")
