# -*- coding: utf-8 -*-
"""阶段1：完整提取所有命令对象 + Block.commandList → dialog_graph.json
每个命令节点: pid, cls, itemId, block, 以及类特定字段（text/targetBlock/rule 等）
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

def rstr(raw, off, max_len=600):
    if off + 4 > len(raw): return None
    n = struct.unpack("<i", raw[off:off+4])[0]
    if n < 0 or n > max_len or off + 4 + n > len(raw): return None
    try:
        s = raw[off+4:off+4+n].decode("utf-8")
        return s, off + 4 + n + ((4 - n % 4) % 4)
    except Exception:
        return None

def rpptr(raw, off):
    if off + 12 > len(raw): return None
    fid = struct.unpack("<i", raw[off:off+4])[0]
    pid = struct.unpack("<q", raw[off+4:off+12])[0]
    return pid, off + 12

# ---- 收集全部对象 ----
all_objs = {}   # pid -> dict
blocks = {}
variables = {}
flowcharts = {}

for fname, path in FILES.items():
    env = UnityPy.load(path)
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour": continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 40: continue
        sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
        info = smap.get(sc_pid)
        if not info: continue
        asm, ns, cls = info
        pid = obj.path_id
        itemId = struct.unpack("<i", raw[32:36])[0]

        if cls == "Block":
            ln = struct.unpack("<i", raw[72:76])[0]
            name = None
            off = 76 + ln + ((4 - ln % 4) % 4) if 0 <= ln <= 300 and 76+ln <= len(raw) else None
            if off is not None:
                try: name = raw[76:76+ln].decode("utf-8")
                except Exception: name = None
            blocks[pid] = {"name": name or f"<{pid}>", "file": fname, "commands": []}
        elif cls == "Flowchart":
            r = rstr(raw, 32, 200)
            flowcharts[pid] = {"name": r[0] if r else f"<{pid}>", "file": fname}
        elif cls in VAR_CLASSES:
            r = rstr(raw, 36, 200)
            variables[pid] = {"cls": cls, "key": r[0] if r else None, "file": fname}
        else:
            node = {"pid": pid, "cls": cls, "itemId": itemId, "file": fname, "size": len(raw)}
            # 类特定字段
            if cls in ("PlayerChoice", "DefaultChoice"):
                r = rstr(raw, 40, 400)
                if r:
                    node["text"], off = r
                    tb = rpptr(raw, off)
                    if tb: node["targetBlock"] = tb[0]
            elif cls in ("CallBlock",):
                tb = rpptr(raw, 40)
                if tb: node["targetBlock"] = tb[0]
            elif cls == "InvisibleChoice":
                node["rule"] = struct.unpack("<i", raw[40:44])[0] if len(raw) >= 44 else None
                tb = rpptr(raw, 44)
                if tb: node["targetBlock"] = tb[0]
            elif cls == "AliyaMessage":
                r = rstr(raw, 40, 500)
                if r: node["text"] = r[0][:120]
            elif cls == "PlayerInput":
                r = rstr(raw, 40, 200)
                if r: node["text"] = r[0][:80]
            elif cls == "If":
                # 扫描变量引用与条件字符串
                ss, vr = [], []
                i = 40
                while i < len(raw) - 4:
                    r = rstr(raw, i, 60)
                    if r and r[0].strip() and len(r[0].strip()) >= 2 and r[0] != "\x00":
                        ss.append(r[0])
                    i += 4
                i = 40
                while i + 12 <= len(raw):
                    fid = struct.unpack("<i", raw[i:i+4])[0]
                    v = struct.unpack("<q", raw[i+4:i+12])[0]
                    if fid == 0 and v in VARSET_PLACEHOLDER if False else False:
                        pass
                    i += 4
                node["cond_strings"] = ss[:8]
            elif cls == "SetVariable":
                ss = []
                i = 40
                while i < len(raw) - 4:
                    r = rstr(raw, i, 60)
                    if r and r[0].strip() and len(r[0].strip()) >= 1:
                        ss.append(r[0])
                    i += 4
                node["set_strings"] = ss[:6]
            elif cls == "ConfigSpecialEnd":
                r = rstr(raw, 40, 200)
                node["name"] = r[0] if r else None
            elif cls == "GetAchievement":
                r = rstr(raw, 40, 200)
                if r: node["achievement"] = r[0]
            elif cls == "CallFlowchart":
                r = rstr(raw, 40, 200)
                if r: node["target"] = r[0]
            elif cls == "CallDailyPart":
                r = rstr(raw, 40, 200)
                if r: node["target"] = r[0]
            elif cls == "ChangeBGMusic":
                r = rstr(raw, 40, 200)
                if r: node["music"] = r[0]
            elif cls == "WaitTime":
                node["duration"] = round(struct.unpack("<f", raw[40:44])[0], 2) if len(raw) >= 44 else None
            all_objs[pid] = node

# If 变量引用（需要 variables 先建好，二次扫描）
for pid, node in all_objs.items():
    if node["cls"] in ("If", "SetVariable"):
        # 重新读取
        pass  # 变量引用在阶段2图分析中用 PPtr 扫描补充

# ---- Block.commandList 解析 ----
CMD_CLASSES = set()
for pid, n in all_objs.items():
    CMD_CLASSES.add(n["cls"])

for fname, path in FILES.items():
    env = UnityPy.load(path)
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour": continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        if len(raw) < 100: continue
        sc_file, sc_pid = struct.unpack("<iq", raw[16:28])
        if sc_pid not in (405,):  # Fungus.Block
            # sharedassets0 的 Block script pid 可能不同
            info = smap.get(sc_pid)
            if not info or info[2] != "Block": continue
        if obj.path_id not in blocks: continue
        ln = struct.unpack("<i", raw[72:76])[0]
        if not (0 <= ln <= 300 and 76+ln <= len(raw)): continue
        off = 76 + ln + ((4 - ln % 4) % 4)
        dlen = struct.unpack("<i", raw[off:off+4])[0]
        if not (0 <= dlen <= 500 and off+4+dlen <= len(raw)): continue
        doff = off + 4 + dlen + ((4 - dlen % 4) % 4)
        cnt_off = doff + 12
        if cnt_off + 4 > len(raw): continue
        cnt = struct.unpack("<i", raw[cnt_off:cnt_off+4])[0]
        if not (0 <= cnt and cnt_off + 4 + cnt*12 <= len(raw)): continue
        cmds = []
        for i in range(cnt):
            o = cnt_off + 4 + i*12
            fid = struct.unpack("<i", raw[o:o+4])[0]
            cpid = struct.unpack("<q", raw[o+4:o+12])[0]
            if fid == 0 and cpid in all_objs:
                cmds.append(cpid)
                all_objs[cpid]["block"] = obj.path_id
                all_objs[cpid]["order"] = i
        blocks[obj.path_id]["commands"] = cmds

# 统计
in_block = sum(1 for n in all_objs.values() if "block" in n)
cls_cnt = Counter(n["cls"] for n in all_objs.values())
print(f"命令对象: {len(all_objs)} (其中 {in_block} 个已挂到 Block)")
print(f"Block: {len(blocks)} | Flowchart: {len(flowcharts)} | Variable: {len(variables)}")
print("命令类型:", dict(cls_cnt.most_common(15)))

# Flowchart 名字
print("\nFlowchart 名字:", [f["name"] for f in list(flowcharts.values())[:20]])

out = {
    "commands": all_objs, "blocks": {str(k): v for k, v in blocks.items()},
    "flowcharts": {str(k): v for k, v in flowcharts.items()},
    "variables": {str(k): v for k, v in variables.items()},
}
with open(f"{ANA}\\dialog_graph.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False)
print(f"\n已保存 dialog_graph.json ({len(json.dumps(out))//1024} KB)")
