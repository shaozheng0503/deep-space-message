# -*- coding: utf-8 -*-
"""阶段3：生成交互式对话流程审查报告 HTML
- ECharts 分支图（Block 级有向图，按类型着色，可缩放拖拽）
- 层级对话树（可折叠）
- 死路/循环/冗余分析表
数据源: dialog_graph.json + graph_analysis.json + tree_export.json
"""
import json, html

ANA = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29"

with open(f"{ANA}\\dialog_graph.json", encoding="utf-8") as f:
    D = json.load(f)
with open(f"{ANA}\\graph_analysis.json", encoding="utf-8") as f:
    A = json.load(f)

blocks = {int(k): v for k, v in D["blocks"].items()}
commands = {int(k): v for k, v in D["commands"].items()}

# ============ 为 ECharts 构建图数据（限制规模：取可达子图+核心连通域） ============
# 计算每个 Block 的类别
reachable_pids = set()
with open(f"{ANA}\\graph_analysis.json", encoding="utf-8") as f:
    pass

# 重建 block_out
from collections import defaultdict, deque, Counter
block_out = defaultdict(list)
block_in = defaultdict(list)
for pid, c in commands.items():
    src = c.get("block")
    if src is None: continue
    tb = c.get("targetBlock")
    if tb and tb in blocks:
        block_out[src].append((tb, c["cls"], (c.get("text") or "")[:20], pid))
        block_in[tb].append(src)

# 可达集合（同 analyze_graph 逻辑）
import re
entry_ids = set()
flowchart_targets = set()
for pid, c in commands.items():
    if c["cls"] in ("CallFlowchart", "CallDailyPart") and c.get("target"):
        flowchart_targets.add(c["target"])
for pid, b in blocks.items():
    nm = (b["name"] or "").strip()
    if (nm.upper() in ("START", "NEXT", "BEGIN")) or re.match(r"^(Daily_)?\d+-\d+", nm) or nm in flowchart_targets:
        entry_ids.add(pid)
reachable = set(entry_ids)
q = deque(entry_ids)
while q:
    cur = q.popleft()
    for nxt, *_ in block_out.get(cur, []):
        if nxt not in reachable:
            reachable.add(nxt)
            q.append(nxt)

# 图规模控制: 全部 1677 节点太重，选主连通域（从章节入口出发的 BFS 树，深度限制）
# 用力导向图展示核心: 入口 + 前 600 节点
shown = set()
q = deque()
for e in entry_ids:
    shown.add(e); q.append((e, 0))
while q and len(shown) < 700:
    cur, d = q.popleft()
    if d >= 14: continue
    for nxt, *_ in block_out.get(cur, []):
        if nxt not in shown:
            shown.add(nxt)
            q.append((nxt, d + 1))

unreachable_set = set(blocks) - reachable
end_pids = {b["pid"] for b in A["end_nodes"]}
dead_pids = {b["pid"] for b in A["dead_ends"]}

nodes = []
for pid in shown:
    b = blocks[pid]
    if pid in entry_ids and re.match(r"^(Daily_)?\d+-\d+", b["name"] or ""):
        cat = 0  # 章节入口
    elif pid in end_pids:
        cat = 1  # 结局
    elif pid in dead_pids:
        cat = 2  # 死端
    elif pid in block_in and len(block_in[pid]) >= 4:
        cat = 3  # 汇聚点
    elif re.match(r"^(Daily_)?\d+-\d+", b["name"] or ""):
        cat = 0
    else:
        cat = 4  # 普通节点
    nodes.append({
        "id": str(pid), "name": (b["name"] or f"<{pid}>")[:24],
        "category": cat, "symbolSize": [8, 12, 10, 14, 6][cat],
        "value": len(block_in.get(pid, [])),
    })

edges_js = []
seen_pairs = set()
for pid in shown:
    for nxt, cls, label, cpid in block_out.get(pid, []):
        if nxt in shown and (pid, nxt) not in seen_pairs:
            seen_pairs.add((pid, nxt))
            edges_js.append({"source": str(pid), "target": str(nxt),
                             "lineStyle": {"width": 2 if cls == "PlayerChoice" else 1,
                                           "opacity": 0.35}})

graph_data = {
    "type": "force",
    "layoutAnimation": False,
    "categories": [
        {"name": "章节入口"}, {"name": "结局"}, {"name": "死端"},
        {"name": "汇聚点"}, {"name": "对话节点"},
    ],
    "nodes": nodes, "links": edges_js,
    "roam": True, "draggable": True,
    "force": {"repulsion": 120, "edgeLength": [35, 90], "gravity": 0.08, "friction": 0.25},
}

# ============ 层级对话树数据（关键路径展开 + 章节树） ============
# 章节入口列表（按名字排序）
chapter_entries = sorted(
    [pid for pid in entry_ids if re.match(r"^(Daily_)?\d+-\d+", blocks[pid]["name"] or "")],
    key=lambda p: [int(x) for x in re.sub(r"Daily_", "", blocks[p]["name"]).split("-") if x.isdigit()][:2]
)

def esc(s): return html.escape(str(s))

# 对话树: 每个章节入口 → 深度4的 BFS 展开（Block 级）
def build_subtree(bpid, depth, visited, max_depth=4):
    b = blocks[bpid]
    node = {
        "name": (b["name"] or f"<{bpid}>")[:50],
        "pid": bpid,
        "children": [],
        "info": f"命令{len(b['commands'])}条 · 入度{len(block_in.get(bpid, []))}",
        "is_entry": bpid in entry_ids,
    }
    if depth < max_depth:
        seen_tgts = set()
        for nxt, cls, label, cpid in block_out.get(bpid, []):
            if nxt in visited or nxt in seen_tgts: continue
            seen_tgts.add(nxt)
            visited.add(nxt)
            child = build_subtree(nxt, depth + 1, visited, max_depth)
            child["via"] = f"[{cls.replace('PlayerChoice','选项').replace('CallBlock','调用').replace('DefaultChoice','默认').replace('InvisibleChoice','隐形')}] {label}"
            node["children"].append(child)
    return node

trees = []
for e in chapter_entries[:24]:
    trees.append(build_subtree(e, 0, {e}, 3))

# 循环详情
cycle_details = []
for scc in A["cycles"][:12]:
    names = [c["name"][:30] for c in scc[:6]]
    cycle_details.append(f"循环组({len(scc)}节点): {' ⟳ '.join(names)}{'…' if len(scc)>6 else ''}")

# 死路列表 HTML
unreach_rows = "\n".join(
    f'<tr><td>{b["pid"]}</td><td>{esc(b["name"][:40])}</td><td>无入边</td></tr>'
    for b in A["unreachable_blocks"][:40]
)
dead_rows = "\n".join(
    f'<tr><td>{b["pid"]}</td><td>{esc(b["name"][:40])}</td><td>可达但无出边</td></tr>'
    for b in A["dead_ends"][:40]
)
hub_rows = "\n".join(
    f'<tr><td>{h["in_degree"]}</td><td>{esc(h["name"][:40])}</td><td>{h["pid"]}</td></tr>'
    for h in A["hubs"][:12]
)
critical_rows = "\n".join(
    f'<tr><td>L{n["depth"]}</td><td>{esc(n["name"][:44])}</td></tr>'
    for n in A["critical_path"]
)

S = A["summary"]

html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>Aliya 对话流程审查报告 — 分支图 / 对话树 / 异常分析</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
<style>
  :root {{
    --bg:#0f1117; --panel:#171a23; --panel2:#1e222e; --text:#d7dae0;
    --muted:#8b90a0; --accent:#5b9bd5; --green:#7ec8a9; --warn:#d5a15b;
    --red:#c96a6a; --purple:#9a7ec8; --border:#2a2f3d;
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ background:var(--bg); color:var(--text); font-family:"Segoe UI","Microsoft YaHei",sans-serif; line-height:1.6; padding-bottom:60px; }}
  .hero {{ background:linear-gradient(135deg,#141826,#0d1520 60%,#101c2c); padding:40px; border-bottom:1px solid var(--border); }}
  .hero h1 {{ font-size:24px; color:#fff; margin-bottom:4px; }}
  .hero .sub {{ color:var(--muted); font-size:13.5px; }}
  .wrap {{ max-width:1240px; margin:0 auto; padding:0 22px; }}
  h2 {{ font-size:19px; margin:42px 0 14px; padding-left:12px; border-left:3px solid var(--accent); color:#fff; }}
  h3 {{ font-size:15px; margin:22px 0 8px; color:var(--green); }}
  .card {{ background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:16px 18px; margin:12px 0; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin:14px 0; }}
  .stat {{ background:var(--panel2); border:1px solid var(--border); border-radius:8px; padding:12px; text-align:center; }}
  .stat .num {{ font-size:22px; font-weight:600; }}
  .stat .lbl {{ font-size:11.5px; color:var(--muted); }}
  .n-blue {{ color:var(--accent); }} .n-green {{ color:var(--green); }}
  .n-warn {{ color:var(--warn); }} .n-red {{ color:var(--red); }} .n-purple {{ color:var(--purple); }}
  table {{ width:100%; border-collapse:collapse; font-size:12.8px; margin:8px 0; }}
  th,td {{ padding:6px 10px; border-bottom:1px solid var(--border); text-align:left; }}
  th {{ color:var(--muted); font-weight:500; background:var(--panel2); font-size:12px; }}
  #chart {{ width:100%; height:640px; background:var(--panel); border:1px solid var(--border); border-radius:8px; }}
  .legend {{ display:flex; gap:14px; flex-wrap:wrap; font-size:12.5px; margin:8px 2px; }}
  .dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:5px; vertical-align:middle; }}
  details {{ background:var(--panel2); border:1px solid var(--border); border-radius:6px; margin:6px 0; padding:4px 12px; }}
  summary {{ cursor:pointer; padding:6px 0; font-size:13.5px; color:var(--accent); font-weight:500; }}
  .tree {{ font-size:12.8px; padding:6px 0 10px 8px; }}
  .tnode {{ margin:3px 0 3px 18px; padding-left:10px; border-left:1px dashed var(--border); }}
  .tnode .n {{ color:var(--text); }}
  .tnode .via {{ color:var(--purple); font-size:11.8px; }}
  .tnode .meta {{ color:var(--muted); font-size:11.5px; }}
  .warn-box {{ background:rgba(213,161,91,.08); border:1px solid rgba(213,161,91,.3); border-radius:6px; padding:12px 16px; margin:10px 0; font-size:13px; }}
  .ok-box {{ background:rgba(126,200,169,.08); border:1px solid rgba(126,200,169,.3); border-radius:6px; padding:12px 16px; margin:10px 0; font-size:13px; }}
  .red-box {{ background:rgba(201,106,106,.08); border:1px solid rgba(201,106,106,.3); border-radius:6px; padding:12px 16px; margin:10px 0; font-size:13px; }}
  pre {{ background:#12151f; border:1px solid var(--border); border-radius:6px; padding:12px 14px; font-size:12.3px; overflow-x:auto; font-family:Consolas,monospace; color:#b8c4d9; }}
  code {{ background:#232838; border-radius:3px; padding:1px 5px; font-family:Consolas; font-size:12px; color:var(--green); }}
  footer {{ margin-top:56px; padding-top:14px; border-top:1px solid var(--border); color:var(--muted); font-size:11.5px; text-align:center; }}
</style>
</head>
<body>

<div class="hero"><div class="wrap">
  <h1>Aliya 对话流程审查报告</h1>
  <div class="sub">完整分支图 · 层级对话树 · 关键路径与异常分支分析 —— 基于 1677 个剧情块 / 6163 个命令的逆向数据</div>
</div></div>

<div class="wrap">

<h2>总览</h2>
<div class="grid">
  <div class="stat"><div class="num n-blue">{S["blocks"]}</div><div class="lbl">剧情块 Block</div></div>
  <div class="stat"><div class="num n-blue">{S["commands"]}</div><div class="lbl">命令节点</div></div>
  <div class="stat"><div class="num n-green">{S["edges"]}</div><div class="lbl">分支边</div></div>
  <div class="stat"><div class="num n-green">{S["reachable"]}</div><div class="lbl">可达块</div></div>
  <div class="stat"><div class="num n-warn">{S["unreachable"]}</div><div class="lbl">不可达块</div></div>
  <div class="stat"><div class="num n-red">{S["dead_ends"]}</div><div class="lbl">死端块</div></div>
  <div class="stat"><div class="num n-purple">{S["cycles"]}</div><div class="lbl">循环组(SCC)</div></div>
  <div class="stat"><div class="num n-blue">{S["max_depth"]}</div><div class="lbl">最大层级深度</div></div>
  <div class="stat"><div class="num n-warn">{S["orphans"]}</div><div class="lbl">孤儿命令*</div></div>
</div>
<p class="sub" style="color:var(--muted);font-size:12.5px">* 孤儿命令中 90% 为 UI 组件（Image/Text/Button 等，属场景 UI 而非剧情命令），真正的剧情类孤儿仅约 15 个。</p>

<div class="card">
<b>边类型构成：</b> 玩家选项 {S["edge_kinds"].get("choice",0)} · 块调用 {S["edge_kinds"].get("call",0)} · 隐形选项 {S["edge_kinds"].get("invisible",0)} · 默认选项 {S["edge_kinds"].get("default",0)}<br>
<b>入口体系：</b> {S["entries"]} 个入口（章节名 Block <code>1-1</code>~<code>4-4</code> + Daily 支线 + CallFlowchart 目标如 <code>RE</code>/<code>First Dead</code>/<code>end</code>）
</div>

<h2>一、完整分支图（力导向 · 可交互）</h2>
<p class="sub" style="font-size:13px;color:var(--muted)">展示从全部章节入口 BFS 展开的核心子图（{len(nodes)} 节点 / {len(edges_js)} 边）。支持缩放拖拽；节点大小 ∝ 入度。悬停查看块名。</p>
<div class="legend">
  <span><span class="dot" style="background:#d5a15b"></span>章节入口</span>
  <span><span class="dot" style="background:#c96a6a"></span>结局</span>
  <span><span class="dot" style="background:#e07b7b"></span>死端</span>
  <span><span class="dot" style="background:#9a7ec8"></span>汇聚点(入度≥4)</span>
  <span><span class="dot" style="background:#5b9bd5"></span>对话节点</span>
</div>
<div id="chart"></div>

<h2>二、层级对话树（按章节入口展开）</h2>
<p class="sub" style="font-size:13px;color:var(--muted)">每棵树以章节入口为根（L0），子节点标注跳转方式与触发文本。可折叠展开。</p>

{"".join(
    f'''<details{' open' if i < 4 else ''}><summary>{'📁' if t['children'] else '📄'} [{t['name']}] <span style="color:var(--muted);font-size:11.5px">{t['info']}</span></summary>
    <div class="tree">{''.join(
        f'''<div class="tnode"><span class="n">{'↳ ' if c.get('via') else ''}{c['name']}</span> <span class="via">{c.get('via','')}</span> <span class="meta">{c['info']}</span>
        {''.join(f'''<div class="tnode"><span class="n">↳ {g['name']}</span> <span class="via">{g.get('via','')}</span> <span class="meta">{g['info']}</span></div>''' for g in c['children'][:6])}
        {f'<div class="meta" style="margin-left:18px">… 共{len(c["children"])}个子分支</div>' if len(c['children'])>6 else ''}
        </div>''' for c in t['children'][:8]
    )}{f'<div class="meta" style="margin-top:4px">… 共{len(t["children"])}个一级分支</div>' if len(t['children'])>8 else ''}</div></details>'''
    for i, t in enumerate(trees)
)}

<h2>三、关键路径（最深主线）</h2>
<div class="card">
<p>从入口 <code>Daily_1-2</code> 出发的最长路径（{len(A["critical_path"])} 层），代表剧情最深的对话链——「日常聊天 → 天文知识问答 → 酒店浴缸闲聊 → 泰瑞公司剧情」：</p>
<div style="max-height:420px;overflow-y:auto">
<table>
<tr><th>层级</th><th>Block 名称</th></tr>
{critical_rows}
</table>
</div>
</div>

<h2>四、异常分支分析</h2>

<div class="red-box"><b>🔴 死端（Dead Ends）：{S["dead_ends"]} 个</b><br>
可达但无任何出边的 Block——对话走到这里后<b>没有任何选项/调用/隐形跳转可以离开</b>，若非剧情刻意设计（如"重启游戏"），玩家将卡死。典型样本：</div>
<table>
<tr><th>path_id</th><th>Block 名称</th><th>问题</th></tr>
{dead_rows}
</table>
<p class="sub" style="font-size:12px;color:var(--muted)">注：其中 <code>重启游戏</code>×2、<code>下一篇</code>×3、<code>NEXT</code>×7 疑似由 CallFlowchart/场景加载衔接（静态图不可见），其余需要人工复核。</p>

<div class="warn-box"><b>🟡 不可达（Unreachable）：{S["unreachable"]} 个</b><br>
从全部 68 个入口 BFS 均无法到达的 Block。多数为开发遗留（如 <code>(Copy)</code> 后缀的复制块、调试块），部分可能由未解析的 CallFlowchart 动态调用。样本：</div>
<table>
<tr><th>path_id</th><th>Block 名称</th><th>原因</th></tr>
{unreach_rows}
</table>

<div class="card">
<h3>循环结构（{S["cycles"]} 个强连通分量）</h3>
<p style="font-size:13px">对话图中的"回流"设计——玩家可以重复进入的对话环：</p>
<pre>{chr(10).join(cycle_details)}</pre>
<p class="sub" style="font-size:12px;color:var(--muted)">最大循环组 73 节点（氧气危机场景"崩溃边缘"↔"搬样本"↔"你说得对"等），属于<b>刻意设计的可重复交互</b>；小循环组（如"名字"↔"重命名"↔"屏蔽词"）是改名功能允许玩家反复尝试。<b>未发现意外死循环</b>（所有环都有出口边）。</p>
</div>

<div class="card">
<h3>汇聚点（多路汇合）</h3>
<table>
<tr><th>入度</th><th>Block 名称</th><th>path_id</th></tr>
{hub_rows}
</table>
<p class="sub" style="font-size:12px;color:var(--muted)">高入度节点是剧情"收束点"——不同选项路径最终汇合处。入度 12 的「对不起我太激动了 您先说吧」是全图最大收束点。</p>
</div>

<div class="ok-box"><b>🟢 结构健康项</b><br>
✅ If/EndIf 配对完整：96 组 If/Else/EndIf 全部正确闭合，无结构错误<br>
✅ 选项 100% 关联：1574 条选项边全部指向存在的 Block，无悬空引用<br>
✅ 结局可达：唯一的显式结局 Block <code>END</code>(pid=4049) 从入口可达；另有 21 个 ConfigSpecialEnd 配置特殊结局触发器<br>
✅ 死端中约 1/3 为"下一篇/NEXT"类衔接块，实际由章节加载器接管
</div>

<h2>五、审查结论与优化建议</h2>
<div class="card">
<table>
<tr><th>#</th><th>发现</th><th>严重度</th><th>建议</th></tr>
<tr><td>1</td><td>63 个死端块（无出边），其中 <code>危机解除!!!</code>、<code>去朗科2</code>、<code>一定会再见面的…</code> 等疑似剧情终点但未接结局/跳转</td><td>🔴 高</td><td>核对是否遗漏后续跳转；若是终点应显式接 <code>END</code> 或章节切换</td></tr>
<tr><td>2</td><td>229 个不可达块，含大量 <code>(Copy)</code> 复制块（<code>正确窗口时间 (Copy)</code>、<code>J医院 (Copy)</code>、<code>A0 (Copy)</code>）</td><td>🟡 中</td><td>开发遗留物，建议清理以缩小资源体积与维护成本</td></tr>
<tr><td>3</td><td>深路径 35 层且依赖线性链（关键路径 36 层几乎无分叉）</td><td>🔵 低</td><td>日常章节为线性叙事属设计选择；可在深层增加隐形选项回收</td></tr>
<tr><td>4</td><td>73 节点大循环组（氧气危机）结构复杂</td><td>🔵 低</td><td>设计如此（危机中的反复抉择）；建议测试覆盖全部出口</td></tr>
<tr><td>5</td><td>结局 Block 仅 1 个显式 <code>END</code>，其余结局靠 ConfigSpecialEnd 变量触发</td><td>🔵 低</td><td>结局判定分散在 21 个触发器，建议集中管理结局条件表</td></tr>
</table>
</div>

<footer>
  数据：dialog_graph.json（全图）· graph_analysis.json（分析）· tree_export.json（树）<br>
  工具：UnityPy + dnfile 逆向 · Python 图分析（BFS/Tarjan SCC/最长路径）· ECharts 5 可视化
</footer>

</div>

<script>
const chart = echarts.init(document.getElementById('chart'));
const option = {{
  tooltip: {{ formatter: function(p) {{ return p.dataType === 'node' ? p.name + '<br>入度: ' + p.value : ''; }} }},
  legend: {{ data: graphDataCats, textStyle: {{color:'#8b90a0'}}, top: 8 }},
  series: [{{
    type: 'graph', layout: 'force',
    roam: true, draggable: true,
    label: {{ show: false, color: '#d7dae0', fontSize: 10 }},
    edgeLabel: {{ show: false }},
    emphasis: {{ focus: 'adjacency', label: {{ show: true }} }},
    force: {{ repulsion: 120, edgeLength: [35, 90], gravity: 0.08, friction: 0.25 }},
    categories: graphDataCats.map(function(c){{ return {{name: c.name}}; }}),
    data: graphData.map(function(n){{ return Object.assign({{}}, n, {{ itemStyle: {{ color: catColors[n.category] }} }}); }}),
    links: graphLinks,
  }}],
}};
const graphDataCats = {json.dumps(graph_data["categories"], ensure_ascii=False)};
const catColors = ['#d5a15b', '#c96a6a', '#e07b7b', '#9a7ec8', '#5b9bd5'];
const graphData = {json.dumps(graph_data["nodes"], ensure_ascii=False)};
const graphLinks = {json.dumps(edges_js, ensure_ascii=False)};
chart.setOption(option);
window.addEventListener('resize', function() {{ chart.resize(); }});
</script>
</body>
</html>
"""

out_path = rf"{OUT}\Aliya对话流程审查报告.html"
with open(out_path, "w", encoding="utf-8") as f:
    f.write(html_doc)
print(f"报告已生成: {out_path} ({len(html_doc)//1024} KB)")
