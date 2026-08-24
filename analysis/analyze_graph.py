# -*- coding: utf-8 -*-
"""阶段2：图分析 —— 可达性/死路/循环/关键路径/层级对话树
输入: dialog_graph.json
输出: graph_analysis.json + tree_export.json
"""
import json
from collections import defaultdict, deque, Counter

ANA = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"
with open(f"{ANA}\\dialog_graph.json", encoding="utf-8") as f:
    D = json.load(f)

commands = {int(k): v for k, v in D["commands"].items()}
blocks = {int(k): v for k, v in D["blocks"].items()}
variables = {int(k): v for k, v in D["variables"].items()}

# ============ 1. Block 级有向图 ============
# 边: A --[选项文本/调用/隐形]--> B
edges = []  # (src_block, dst_block, kind, label, cmd_pid)
block_out = defaultdict(list)
block_in = defaultdict(list)

for pid, c in commands.items():
    src = c.get("block")
    if src is None: continue
    tb = c.get("targetBlock")
    if tb and tb in blocks:
        kind = {
            "PlayerChoice": "choice", "DefaultChoice": "default",
            "CallBlock": "call", "InvisibleChoice": "invisible",
        }.get(c["cls"], "other")
        label = c.get("text") or c.get("rule") or ""
        if c["cls"] == "InvisibleChoice":
            label = f"[隐形规则{c.get('rule')}]"
        elif c["cls"] == "CallBlock":
            label = "[调用]"
        elif c["cls"] == "DefaultChoice":
            label = "[默认]"
        edges.append((src, tb, kind, label, pid))
        block_out[src].append((tb, kind, label, pid))
        block_in[tb].append((src, kind, pid))

print(f"Block 级边数: {len(edges)}")
kinds = Counter(e[2] for e in edges)
print("边类型:", dict(kinds))

# ============ 2. 入口点识别 ============
# Fungus 默认入口: 名字含 START/Start/入口 的 Block；或入度=0 的 Block
entries = []
for pid, b in blocks.items():
    nm = (b["name"] or "").strip()
    if nm and nm.upper() in ("START", "BEGIN", "NEW GAME", "开始", "游戏开始", "NEXT", "GAMESTART"):
        entries.append(("named", pid, nm))
zero_in = [pid for pid in blocks if pid not in block_in]
print(f"\n命名入口: {[(t, blocks[p]['name']) for t, p, _ in entries][:10]}")
print(f"入度=0 的 Block: {len(zero_in)} 个")

# CallFlowchart 目标名匹配（跨 Flowchart 入口）
flowchart_calls = {}
for pid, c in commands.items():
    if c["cls"] in ("CallFlowchart", "CallDailyPart") and c.get("target"):
        flowchart_calls.setdefault(c["target"], []).append(pid)
print(f"CallFlowchart 目标: {list(flowchart_calls.keys())[:15]}")

# Block 名与 CallFlowchart 目标匹配 → 额外入口
for tgt_name in flowchart_calls:
    for pid, b in blocks.items():
        if b["name"] == tgt_name:
            entries.append(("flowchart_call", pid, tgt_name))
            break

# ============ 3. 可达性分析（从所有入口 BFS） ============
entry_ids = [p for _, p, _ in entries]
# 若无明确入口，用全部入度0点
if not entry_ids:
    entry_ids = zero_in
# 加上 Daily_/章节名 Block（Fungus 流程图可被外部直接触发）
import re
for pid, b in blocks.items():
    nm = (b["name"] or "").strip()
    if re.match(r"^(Daily_)?\d+-\d+", nm) or nm in flowchart_calls:
        entry_ids.append(pid)

entry_ids = list(set(entry_ids))
print(f"\n入口总数: {len(entry_ids)}")

reachable = set()
q = deque(entry_ids)
reachable.update(entry_ids)
while q:
    cur = q.popleft()
    for nxt, kind, label, pid in block_out.get(cur, []):
        if nxt not in reachable:
            reachable.add(nxt)
            q.append(nxt)

unreachable = [pid for pid in blocks if pid not in reachable]
print(f"可达 Block: {len(reachable)}/{len(blocks)}")
print(f"不可达(死路) Block: {len(unreachable)}")

# ============ 4. 死端（无出边且非结局类） ============
end_names = {"end", "结局", "gameover", "game over", "the end", "fin"}
dead_ends = []
for pid in reachable:
    if pid not in block_out or not block_out[pid]:
        nm = (blocks[pid]["name"] or "").lower()
        is_end = any(k in nm for k in end_names) or "END" in (blocks[pid]["name"] or "").upper()
        dead_ends.append((pid, blocks[pid]["name"], is_end))
true_dead = [d for d in dead_ends if not d[2]]
end_nodes = [d for d in dead_ends if d[2]]
print(f"叶子 Block: {len(dead_ends)} (其中疑似结局 {len(end_nodes)}，死端 {len(true_dead)})")

# ============ 5. 循环检测（SCC 强连通分量） ============
# Tarjan
index_counter = [0]
stack, lowlink, index, on_stack = [], {}, {}, set()
sccs = []

def strongconnect(v):
    work = [(v, 0)]
    while work:
        node, pi = work[-1]
        if pi == 0:
            index[node] = index_counter[0]
            lowlink[node] = index_counter[0]
            index_counter[0] += 1
            stack.append(node); on_stack.add(node)
        recurse = False
        neighbors = [n for n, *_ in block_out.get(node, [])]
        for i in range(pi, len(neighbors)):
            w = neighbors[i]
            if w not in index:
                work[-1] = (node, i + 1)
                work.append((w, 0))
                recurse = True
                break
            elif w in on_stack:
                lowlink[node] = min(lowlink[node], index[w])
        if recurse: continue
        if lowlink[node] == index[node]:
            comp = []
            while True:
                w = stack.pop(); on_stack.discard(w)
                comp.append(w)
                if w == node: break
            if len(comp) > 1:
                sccs.append(comp)
        work.pop()
        if work:
            pn = work[-1][0]
            lowlink[pn] = min(lowlink[pn], lowlink[node])

import sys
sys.setrecursionlimit(50000)
for v in list(blocks.keys()):
    if v not in index:
        strongconnect(v)

print(f"\n循环(强连通分量>1): {len(sccs)} 个")
for scc in sccs[:15]:
    names = [blocks[p]["name"][:15] for p in scc[:5]]
    print(f"  SCC[{len(scc)}]: {names}{'...' if len(scc)>5 else ''}")

# ============ 6. 关键路径（最长路径 DAG 近似：BFS 层级） ============
# 用 BFS 从入口分层（忽略循环边）
depth = {}
q = deque()
for e in entry_ids:
    depth[e] = 0
    q.append(e)
while q:
    cur = q.popleft()
    for nxt, kind, label, pid in block_out.get(cur, []):
        if nxt not in depth:
            depth[nxt] = depth[cur] + 1
            q.append(nxt)
max_depth = max(depth.values()) if depth else 0
print(f"\n图最大层级深度: {max_depth}")
deepest = sorted(depth.items(), key=lambda x: -x[1])[:10]
print("最深层 Block:", [(blocks[p]["name"][:20], d) for p, d in deepest])

# 关键路径回溯: 从最深节点回溯到入口
def backtrack(farthest):
    path = [farthest]
    cur = farthest
    while depth[cur] > 0:
        preds = [s for s, kind, pid in block_in.get(cur, []) if s in depth and depth.get(s, 1e9) < depth[cur]]
        if not preds: break
        cur = max(preds, key=lambda s: depth[s])
        path.append(cur)
    return list(reversed(path))

critical_path = backtrack(deepest[0][0]) if deepest else []
print(f"关键路径长度: {len(critical_path)}")
print("关键路径: ", " → ".join(blocks[p]["name"][:12] for p in critical_path[:12]), "...")

# ============ 7. 孤儿命令（未挂到任何 Block） ============
orphans = [pid for pid, c in commands.items() if "block" not in c]
print(f"\n孤儿命令(不在任何 Block commandList): {len(orphans)}")
orphan_cls = Counter(commands[p]["cls"] for p in orphans)
print("孤儿类型:", dict(orphan_cls.most_common(10)))

# ============ 8. If/Else/EndIf 结构校验 ============
# 按 Block 分组检查 If...EndIf 配对
if_errors = []
for pid, c in commands.items():
    if c["cls"] == "If" and "block" in c:
        blk = c["block"]
        cmds_in_blk = [cp for cp in blocks[blk]["commands"] if cp in commands]
        # 在同一 Block 内找 EndIf（顺序上在 If 之后）
        order = {cp: i for i, cp in enumerate(blocks[blk]["commands"])}
        if c.get("order") is not None:
            after = [cp for cp in blocks[blk]["commands"]
                     if order.get(cp, -1) > c["order"] and commands.get(cp, {}).get("cls") == "EndIf"]
            if not after:
                if_errors.append(("If无EndIf", pid, blk))
print(f"If/EndIf 结构错误: {len(if_errors)}")

# ============ 9. 汇聚点与钻石结构 ============
hub_blocks = sorted(block_in.items(), key=lambda x: -len(x[1]))[:15]

# ============ 保存 ============
analysis = {
    "summary": {
        "blocks": len(blocks), "commands": len(commands),
        "edges": len(edges), "edge_kinds": dict(kinds),
        "entries": len(entry_ids), "reachable": len(reachable),
        "unreachable": len(unreachable), "dead_ends": len(true_dead),
        "end_nodes": len(end_nodes), "cycles": len(sccs),
        "max_depth": max_depth, "orphans": len(orphans),
    },
    "entries": [{"pid": p, "name": blocks[p]["name"]} for p in entry_ids[:50]],
    "unreachable_blocks": [{"pid": p, "name": blocks[p]["name"]} for p in unreachable],
    "dead_ends": [{"pid": p, "name": blocks[p]["name"]} for p, _, _ in true_dead],
    "end_nodes": [{"pid": p, "name": blocks[p]["name"]} for p, _, _ in end_nodes],
    "cycles": [[{"pid": p, "name": blocks[p]["name"]} for p in scc] for scc in sccs],
    "critical_path": [{"pid": p, "name": blocks[p]["name"], "depth": depth[p]} for p in critical_path],
    "deepest": [{"pid": p, "name": blocks[p]["name"], "depth": d} for p, d in deepest],
    "hubs": [{"pid": p, "name": blocks[p]["name"], "in_degree": len(v)} for p, v in hub_blocks],
    "orphan_classes": dict(orphan_cls),
    "if_errors": [{"type": t, "pid": p, "block": b} for t, p, b in if_errors[:20]],
}
with open(f"{ANA}\\graph_analysis.json", "w", encoding="utf-8") as f:
    json.dump(analysis, f, ensure_ascii=False, indent=1)
print("\n已保存 graph_analysis.json")

# ============ 10. 层级对话树导出 ============
# 树节点: Block 为基本单位，展开其命令序列
def block_tree_node(bpid, depth_lvl, path_ids):
    b = blocks[bpid]
    cmd_nodes = []
    for cp in b["commands"]:
        c = commands.get(cp)
        if not c: continue
        ntype = {
            "AliyaMessage": "system_msg", "PlayerChoice": "user_choice",
            "DefaultChoice": "default_choice", "CallBlock": "jump",
            "InvisibleChoice": "hidden_choice", "If": "condition",
            "Else": "else", "EndIf": "endif", "SetVariable": "set_var",
            "WaitTime": "wait", "GetAchievement": "achievement",
            "ConfigSpecialEnd": "special_end", "PlayerInput": "user_input",
            "SetHeartRate": "game_mech", "CallFlowchart": "jump_fc",
        }.get(c["cls"], "other")
        node = {
            "id": f"cmd_{cp}", "type": ntype, "cls": c["cls"],
            "order": c.get("order"), "label": (c.get("text") or c.get("target") or c.get("music") or "")[:60],
        }
        cmd_nodes.append(node)
    return {
        "id": f"block_{bpid}", "name": b["name"], "type": "block",
        "depth": depth_lvl, "children": cmd_nodes,
        "next": [{"to": f"block_{t}", "kind": k, "label": l[:40]} for t, k, l, _ in block_out.get(bpid, [])],
    }

# 以每个入口为根生成树（限制深度避免爆炸）
tree = []
for e in entry_ids[:12]:
    root = block_tree_node(e, 0, set())
    tree.append(root)

with open(f"{ANA}\\tree_export.json", "w", encoding="utf-8") as f:
    json.dump({"roots": tree, "stats": analysis["summary"]}, f, ensure_ascii=False, indent=1)
print("已保存 tree_export.json")
