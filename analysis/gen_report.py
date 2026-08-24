# -*- coding: utf-8 -*-
"""生成最终 HTML 分析报告：Aliya 游戏结构 + 开发要素 + 剧情分支系统"""
import json, html
from collections import Counter, defaultdict

ANA = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29"

with open(f"{ANA}\\story_graph.json", encoding="utf-8") as f:
    G = json.load(f)

blocks = {int(k): v for k, v in G["blocks"].items()}
variables = {int(k): v for k, v in G["variables"].items()}
choices = G["choices"]
ifs = G["ifs"]

# ---- 统计 ----
S = G["stats"]
choices_by_item = defaultdict(list)
for c in choices:
    choices_by_item[c["itemId"]].append(c)
multi = {k: v for k, v in choices_by_item.items() if len(v) >= 2}
multi_sizes = Counter(len(v) for v in multi.values())

var_cls = Counter(v["cls"] for v in variables.values())
story_keys = sorted(set(v["key"] for v in variables.values() if not v["key"].startswith("IS_")))

# 入度统计
in_degree = Counter()
for c in choices:
    in_degree[c["targetBlock"]] += 1
for cb in G["callblocks"]:
    in_degree[cb["targetBlock"]] += 1

# 章节统计
import re
chapter_pat = re.compile(r"^(?:Daily_)?(\d+-\d+)")
chapters = defaultdict(int)
for b in blocks.values():
    m = chapter_pat.match(b["name"])
    if m:
        chapters[m.group(1)] += 1

def esc(s):
    return html.escape(str(s))

# 变量表 HTML 行
var_rows = []
for pid in sorted(variables):
    v = variables[pid]
    sys_flag = ' class="sys"' if v["key"].startswith("IS_") else ""
    var_rows.append(f'<tr{sys_flag}><td>{esc(v["key"])}</td><td>{v["cls"].replace("Variable","")}</td><td>{pid}</td><td>{esc(v["file"])}</td></tr>')
var_rows_html = "\n".join(var_rows)

# 选项分支示例（最大组）
big = max(multi.values(), key=len)
big_rows = "\n".join(
    f'<tr><td>{esc(c["text"][:40])}</td><td>→ {esc(blocks.get(c["targetBlock"], {}).get("name","?")[:44])}</td></tr>'
    for c in big[:10]
)

# 高入度 Block
top_blocks = in_degree.most_common(12)
top_rows = "\n".join(
    f'<tr><td>{deg}</td><td>{esc(blocks.get(pid,{}).get("name","?")[:40])}</td><td>{pid}</td></tr>'
    for pid, deg in top_blocks
)

# If 条件示例
if_samples = []
for i in ifs:
    ss = [s for s in i.get("strings", []) if len(s.strip()) > 2 and s != "\x00"]
    vr = [variables[v]["key"] for v in i.get("var_refs", [])]
    if ss or vr:
        if_samples.append((i["pid"], i["itemId"], ss[:4], vr[:3]))
if_rows = "\n".join(
    f'<tr><td>{pid}</td><td>{itemId}</td><td>{esc(", ".join(ss))}</td><td>{esc(", ".join(vr))}</td></tr>'
    for pid, itemId, ss, vr in if_samples[:10]
)

chapter_rows = "\n".join(
    f'<tr><td>{esc(ch)}</td><td>{n}</td></tr>'
    for ch, n in sorted(chapters.items(), key=lambda x: [int(i) for i in x[0].split("-")])
)

html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>Aliya 游戏结构与剧情分支系统分析报告</title>
<style>
  :root {{
    --bg: #0f1117; --panel: #171a23; --panel2: #1e222e;
    --text: #d7dae0; --muted: #8b90a0; --accent: #5b9bd5; --accent2: #7ec8a9;
    --warn: #d5a15b; --border: #2a2f3d;
    --red: #c96a6a; --green: #6ab08c; --purple: #9a7ec8;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: var(--bg); color: var(--text);
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    line-height: 1.65; padding: 0 0 60px 0;
  }}
  .hero {{
    background: linear-gradient(135deg, #141826 0%, #0d1520 60%, #101c2c 100%);
    padding: 48px 40px 40px; border-bottom: 1px solid var(--border);
  }}
  .hero h1 {{ font-size: 26px; margin-bottom: 6px; color: #fff; }}
  .hero .sub {{ color: var(--muted); font-size: 14px; }}
  .hero .meta {{ margin-top: 16px; display: flex; gap: 10px; flex-wrap: wrap; }}
  .tag {{
    background: rgba(91,155,213,.12); border: 1px solid rgba(91,155,213,.35);
    color: var(--accent); border-radius: 4px; padding: 3px 10px; font-size: 12.5px;
  }}
  .tag.g {{ background: rgba(126,200,169,.1); border-color: rgba(126,200,169,.35); color: var(--accent2); }}
  .tag.w {{ background: rgba(213,161,91,.1); border-color: rgba(213,161,91,.35); color: var(--warn); }}
  .wrap {{ max-width: 1060px; margin: 0 auto; padding: 0 24px; }}
  h2 {{
    font-size: 20px; margin: 44px 0 16px; padding-left: 12px;
    border-left: 3px solid var(--accent); color: #fff;
  }}
  h3 {{ font-size: 15.5px; margin: 26px 0 10px; color: var(--accent2); }}
  p {{ margin: 8px 0; font-size: 14px; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 8px; padding: 18px 20px; margin: 12px 0;
  }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin: 14px 0; }}
  .stat {{
    background: var(--panel2); border: 1px solid var(--border); border-radius: 8px;
    padding: 14px 16px; text-align: center;
  }}
  .stat .num {{ font-size: 26px; font-weight: 600; color: var(--accent); }}
  .stat .lbl {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 13px; }}
  th, td {{ padding: 7px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--muted); font-weight: 500; font-size: 12.5px; background: var(--panel2); }}
  tr:hover td {{ background: rgba(91,155,213,.05); }}
  tr.sys td {{ color: var(--muted); }}
  code {{
    background: #232838; border: 1px solid var(--border); border-radius: 3px;
    padding: 1px 6px; font-family: Consolas, monospace; font-size: 12.5px; color: var(--accent2);
  }}
  pre {{
    background: #12151f; border: 1px solid var(--border); border-radius: 6px;
    padding: 14px 16px; overflow-x: auto; font-size: 12.5px; line-height: 1.6;
    font-family: Consolas, monospace; color: #b8c4d9; margin: 10px 0;
  }}
  .note {{ color: var(--muted); font-size: 12.5px; margin-top: 6px; }}
  .arrow {{ color: var(--accent); }}
  .filetree {{ font-family: Consolas, monospace; font-size: 12.5px; white-space: pre; }}
  .ft-dir {{ color: var(--accent); font-weight: 600; }}
  .ft-note {{ color: var(--muted); }}
  .ft-size {{ color: var(--warn); }}
  .flow {{ background: var(--panel2); border-radius: 6px; padding: 14px; margin: 8px 0; }}
  .flow .step {{ display: inline-block; background: rgba(91,155,213,.15); border: 1px solid rgba(91,155,213,.4); padding: 4px 12px; border-radius: 14px; font-size: 12.5px; margin: 3px; }}
  .warn-box {{ background: rgba(213,161,91,.08); border: 1px solid rgba(213,161,91,.3); border-radius: 6px; padding: 12px 16px; margin: 10px 0; font-size: 13px; }}
  .ok-box {{ background: rgba(126,200,169,.08); border: 1px solid rgba(126,200,169,.3); border-radius: 6px; padding: 12px 16px; margin: 10px 0; font-size: 13px; }}
  footer {{ margin-top: 60px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--muted); font-size: 12px; text-align: center; }}
</style>
</head>
<body>

<div class="hero">
  <div class="wrap">
    <h1>《Aliya》游戏结构与剧情分支系统分析报告</h1>
    <div class="sub">Steam 游戏逆向分析 · Unity + Fungus 视觉小说框架 · 全部剧情数据提取</div>
    <div class="meta">
      <span class="tag">引擎：Unity (Mono)</span>
      <span class="tag g">框架：Fungus 视觉小说插件（深度定制）</span>
      <span class="tag w">题材：太空救援 + 微信式聊天叙事</span>
      <span class="tag">分析目录：H:\\SteamLibrary\\steamapps\\common\\Aliya</span>
    </div>
  </div>
</div>

<div class="wrap">

<!-- ============ 第一部分 ============ -->
<h2>一、游戏文件结构分析</h2>

<h3>1.1 引擎识别</h3>
<div class="card">
  <p>通过根目录特征文件确认游戏使用 <b>Unity 引擎（Mono 后端）</b>，版本特征为 Unity 2019~2021 时代构建：</p>
  <ul style="margin:8px 0 4px 20px; font-size:13.5px">
    <li><code>Aliya.exe</code> + <code>UnityPlayer.dll</code> —— Unity 标准游戏主程序</li>
    <li><code>Aliya_Data/</code> —— 资源与脚本数据目录</li>
    <li><code>MonoBleedingEdge/</code> —— Mono 运行时（C# 脚本后端）</li>
    <li><code>Aliya_Data/boot.config</code> —— <code>gfx-threading-mode=6</code>，build-guid <code>2d72d4ff…</code></li>
    <li><code>Aliya_Data/app.info</code> —— <code>DefaultCompany / Aliya</code></li>
  </ul>
  <p class="note">关键发现：<code>Aliya_Data/Managed/Fungus.dll</code> 表明游戏基于开源视觉小说框架 <b>Fungus</b> 深度定制开发，另有 DOTween（动画）、UniTask（异步）、TapSDK（TapTap 平台）等 132 个程序集。</p>
</div>

<h3>1.2 文件组织方式</h3>
<pre class="filetree"><span class="ft-dir">Aliya/</span>
├── Aliya.exe                        <span class="ft-note">游戏主程序</span>
├── UnityPlayer.dll                  <span class="ft-note">Unity 引擎核心</span>
├── MonoBleedingEdge/                <span class="ft-note">C# 运行时</span>
└── <span class="ft-dir">Aliya_Data/</span>
    ├── boot.config                  <span class="ft-note">启动配置</span>
    ├── app.info                     <span class="ft-note">DefaultCompany / Aliya</span>
    ├── globalgamemanagers.assets    <span class="ft-note">全局管理器 + MonoScript 表</span>
    ├── <span class="ft-dir">Managed/ (132 个 DLL)</span>
    │   ├── Assembly-CSharp.dll      <span class="ft-note">★ 游戏全部逻辑代码（含 CustomCommand 命名空间 48 个剧情命令类）</span>
    │   ├── Fungus.dll               <span class="ft-note">★ 视觉小说框架（Block/Command/Variable 体系）</span>
    │   └── DOTween / UniTask / TapSDK ...
    ├── resources.assets             <span class="ft-size">25 MB</span>  <span class="ft-note">★ 主资源包：8002 个 MonoBehaviour 剧情对象</span>
    ├── resources.assets.resS        <span class="ft-size">300 MB</span> <span class="ft-note">音频/纹理流数据</span>
    ├── sharedassets0.assets         <span class="ft-size">2 MB</span>   <span class="ft-note">场景资源 + 本地化文本表</span>
    ├── sharedassets0.assets.resS    <span class="ft-size">71 MB</span>
    └── level0 / level1              <span class="ft-note">场景文件</span></pre>

<h3>1.3 资源构成统计（UnityPy 扫描结果）</h3>
<div class="grid">
  <div class="stat"><div class="num">8002</div><div class="lbl">MonoBehaviour 剧情对象<br>(resources.assets)</div></div>
  <div class="stat"><div class="num">569</div><div class="lbl">Texture2D 纹理</div></div>
  <div class="stat"><div class="num">558</div><div class="lbl">Sprite 精灵图</div></div>
  <div class="stat"><div class="num">12</div><div class="lbl">AudioClip 音频</div></div>
  <div class="stat"><div class="num">13</div><div class="lbl">TextAsset 文本</div></div>
  <div class="stat"><div class="num">635 KB</div><div class="lbl">本地化 CSV<br>(全部剧本文本)</div></div>
</div>

<!-- ============ 第二部分 ============ -->
<h2>二、开发类似游戏所需核心要素</h2>

<div class="card">
<h3>2.1 程序逻辑框架（核心）</h3>
<p>Aliya 的做法：<b>Unity 引擎 + Fungus 开源插件 + 自定义扩展</b>。开发者没有从零写剧情引擎，而是：</p>
<div class="flow">
  <span class="step">Unity 引擎</span> <span class="arrow">→</span>
  <span class="step">Fungus（Flowchart/Block/Command 体系）</span> <span class="arrow">→</span>
  <span class="step">CustomCommand 命名空间 48 个自定义命令类</span> <span class="arrow">→</span>
  <span class="step">微信式聊天 UI</span>
</div>
<p>自定义命令类（Assembly-CSharp.dll 内逆向所得）：</p>
<table>
<tr><th>类别</th><th>命令类</th><th>作用</th></tr>
<tr><td rowspan="3">流程控制</td><td><code>If / Else / EndIf</code></td><td>条件分支（配合变量）</td></tr>
<tr><td><code>CallBlock / CallFlowchart</code></td><td>跳转到其他剧情块/流程图</td></tr>
<tr><td><code>PlayerChoice / InvisibleChoice</code></td><td>玩家可见/隐形选项</td></tr>
<tr><td rowspan="3">游戏机制</td><td><code>SetO2ConsumeFactor / ClampO2Res</code></td><td>氧气资源系统</td></tr>
<tr><td><code>SetHeartRate / EHeartRateLevel</code></td><td>心率系统</td></tr>
<tr><td><code>SetEHValue / BanEHControl / ActivateEOG</code></td><td>太空服/EOG 设备控制</td></tr>
<tr><td rowspan="3">表现层</td><td><code>AliyaMessage</code></td><td>角色消息气泡（1738 个）</td></tr>
<tr><td><code>ChangeBGMusic / EnableRadioMusic</code></td><td>音乐切换</td></tr>
<tr><td><code>GetAchievement / EndMark / ConfigSpecialEnd</code></td><td>成就与结局</td></tr>
</table>
</div>

<div class="card">
<h3>2.2 美术资源</h3>
<table>
<tr><th>类型</th><th>数量</th><th>说明</th></tr>
<tr><td>角色立绘/表情</td><td>558 Sprite</td><td>Aliya（阿莉娅）不同表情、聊天头像</td></tr>
<tr><td>背景与场景图</td><td>569 Texture2D</td><td>太空站、行星地表、UI 背景</td></tr>
<tr><td>UI 元素</td><td>—</td><td>微信式聊天界面（输入框、消息气泡、按钮）</td></tr>
<tr><td>音频</td><td>12 AudioClip + 300MB resS</td><td>BGM、消息提示音、环境音</td></tr>
</table>
<p class="note">美术风格为「手机聊天界面模拟」，核心成本在角色表情差分与 CG，而非大场景。</p>
</div>

<div class="card">
<h3>2.3 剧本文本</h3>
<p>文本全部存储在 <b>本地化 CSV</b>（Key, Description, Standard, en-us, compliance 五列），共 635KB：</p>
<ul style="margin:8px 0 4px 20px; font-size:13.5px">
  <li>位置：<code>sharedassets0.assets</code> 中的 TextAsset <code>localization_2025_4_23</code></li>
  <li>Key 命名规律：<code>AliyaMessage.章节-节.块.命令号</code>（角色台词）、<code>PlayerChoice.章节-节.块.命令号</code>（选项文本）</li>
  <li>条件文本分隔符 <code>|###|</code>：同一 Key 存在多个条件变体，运行时按变量状态选择</li>
  <li>另有术语替换表（SpecialSubstitute）：Aliya→阿莉娅、COSMOS→科斯莫 等 40 余条</li>
</ul>
</div>

<div class="card">
<h3>2.4 最小可行技术栈（开发建议）</h3>
<table>
<tr><th>层</th><th>Aliya 的选择</th><th>平替方案</th></tr>
<tr><td>引擎</td><td>Unity (Mono)</td><td>Unity / Godot</td></tr>
<tr><td>叙事框架</td><td>Fungus（免费开源）</td><td>Fungus / Ink / Naninovel(付费) / Yarn Spinner</td></tr>
<tr><td>对话 UI</td><td>自研微信式聊天 UI</td><td>自研或聊天 UI 模板</td></tr>
<tr><td>本地化</td><td>CSV 文本表 + 运行时替换</td><td>Unity Localization 包</td></tr>
<tr><td>存档</td><td>变量快照 + Block 位置</td><td>Fungus SaveData / JSON</td></tr>
<tr><td>发布</td><td>Steam (TapSDK 登录)</td><td>Steamworks SDK</td></tr>
</table>
</div>

<!-- ============ 第三部分 ============ -->
<h2>三、文案与剧情分支系统解析（核心）</h2>

<div class="ok-box">
<b>逆向成果：</b>通过 dnfile 解析 DLL 元数据 + UnityPy 解析资源二进制布局，成功提取全部剧情结构数据——
<b>{S["blocks"]} 个剧情块、{S["choices"]} 个玩家选项（100% 关联到目标块）、{S["ifs"]} 个 If 条件、{S["elses"]} 个 Else、{S["endifs"]} 个 EndIf、{S["variables"]} 个变量</b>。
</div>

<h3>3.1 Fungus 框架运作原理</h3>
<div class="card">
<p>游戏剧情组织为 <b>Flowchart（流程图）→ Block（块）→ Command（命令）</b> 三级结构：</p>
<pre>Flowchart（58 个，含变量表与全局设置）
  └── Block（{S["blocks"]} 个，每个是一次"对话回合"或"剧情节点"）
        └── Command（有序命令序列：AliyaMessage 发消息 → PlayerChoice 等玩家输入 → If 判断 → CallBlock 跳转）

Block 执行流程:
  AliyaMessage("在吗？")          ← 角色发消息，打字机动效
  → WaitTime(2.0)                 ← 模拟回复延迟
  → PlayerChoice(选项A/选项B/..)  ← 玩家点击回复
       ├─ 选项A → targetBlock=X   ← 每个选项携带 PPtr 指向目标 Block
       ├─ 选项B → targetBlock=Y
       └─ 超时/无选择 → InvisibleChoice 兜底
  → If(KaneDeath == true) → Else → EndIf   ← 变量驱动的剧情分叉
  → CallBlock(下一场景)           ← 跳转拼接剧情链</pre>
</div>

<h3>3.2 逆向出的二进制布局（技术细节）</h3>
<div class="card">
<p>该游戏的 Fungus fork 精简了 Command 基类序列化字段——<b>只保留 itemId + indent 两项</b>（其余 NonSerialized），实测布局：</p>
<table>
<tr><th>对象类型</th><th>大小</th><th>二进制布局</th></tr>
<tr><td><code>PlayerChoice</code></td><td>变长</td><td>MB头(32B) + itemId(4) + indent(4) + <b>text(字符串)</b> + targetBlock(PPtr 12B)</td></tr>
<tr><td><code>If</code></td><td>1604B+</td><td>MB头 + itemId + indent + ifStruct(pos枚举+3个PPtr) + anyOrAll + conditions数组(608B/条) + compareOperator + 变量引用</td></tr>
<tr><td><code>Else / EndIf</code></td><td>40B</td><td>仅 MB头 + itemId + indent（无自身字段）</td></tr>
<tr><td><code>CallBlock</code></td><td>52B</td><td>MB头 + itemId + indent + targetBlock(PPtr)</td></tr>
<tr><td><code>Block</code></td><td>变长</td><td>MB头 + nodePosition(16B) + blockColor(16B) + blockName(字符串@72) + commandList(PPtr数组)</td></tr>
<tr><td><code>BooleanVariable</code></td><td>变长</td><td>MB头 + scope(4) + key(字符串@36) + startValue</td></tr>
</table>
<p class="note">条件表达式（ConditionExpression）内嵌于 If 命令，每条 608B 固定槽位：compareOperator(4B) + variable PPtr + 23 个类型化 Data 槽（booleanData/integerData/floatData/stringData…，实际仅填写用到的类型）。</p>
</div>

<h3>3.3 变量系统（剧情记忆）</h3>
<div class="card">
<p>游戏用 <b>{S["variables"]} 个变量</b> 记录玩家行为，驱动剧情分叉。按类型分布：Boolean {var_cls.get("BooleanVariable",0)} / String {var_cls.get("StringVariable",0)} / Integer {var_cls.get("IntegerVariable",0)}。</p>
<p><b>关键剧情变量示例</b>（决定生死结局/重大分支）：</p>
<table>
<tr><th>变量 key</th><th>类型</th><th>剧情含义（推测自上下文）</th></tr>
<tr><td><code>KaneDeath</code></td><td>Boolean</td><td>角色 Kane（凯恩）是否死亡 —— 直接关联死亡结局分支</td></tr>
<tr><td><code>name</code></td><td>String</td><td>玩家输入的名字（56 个 StringVariable 中 55 个为此键，分布在不同 Flowchart）</td></tr>
<tr><td><code>Love / evil</code></td><td>Boolean</td><td>好感度/道德倾向标记</td></tr>
<tr><td><code>PassWord1~4</code></td><td>String/Bool</td><td>曲率引擎密码谜题（如 <code>0XA89BC52E</code>、<code>018923525</code>）</td></tr>
<tr><td><code>oxygenerator / oxygenok / powerroomok</code></td><td>Boolean</td><td>氧气机/电力室修复进度（生存机制）</td></tr>
<tr><td><code>END_1_IS_GET</code></td><td>Boolean</td><td>结局 1 达成标记（成就系统）</td></tr>
<tr><td><code>samplesave / sitsaveboat / waitsave</code></td><td>Boolean</td><td>救援抉择：样本/座位/等待</td></tr>
</table>
</div>

<h3>3.4 分支网络统计</h3>
<div class="grid">
  <div class="stat"><div class="num">{S["choices"]}</div><div class="lbl">玩家选项总数<br>100% 关联到目标块</div></div>
  <div class="stat"><div class="num">{len(multi)}</div><div class="lbl">多选分支组<br>(同屏 2~18 个选项)</div></div>
  <div class="stat"><div class="num">{S["ifs"]}</div><div class="lbl">If 条件判断</div></div>
  <div class="stat"><div class="num">{S["callblocks"]}</div><div class="lbl">块调用跳转</div></div>
  <div class="stat"><div class="num">{S["invisibles"]}</div><div class="lbl">隐形选项<br>(超时/条件兜底)</div></div>
  <div class="stat"><div class="num">{S["specialends"]}</div><div class="lbl">特殊结局配置</div></div>
</div>

<p><b>选项组规模分布</b>（每组 = 一个决策点的选项数）：{", ".join(f"{k}选项×{v}组" for k, v in sorted(multi_sizes.items()))}</p>

<h4>最大选项组示例（itemId=3，18 个选项）</h4>
<table>
<tr><th>玩家可选文本</th><th>跳转到 Block</th></tr>
{big_rows}
</table>

<h3>3.5 章节结构与剧情走向</h3>
<div class="card">
<p>Block 命名揭示章节结构：<b>章-节</b> 格式（如 <code>1-1</code>、<code>3-4</code>）+ <code>Daily_</code> 日常支线（18 个）：</p>
<table>
<tr><th>章节</th><th>Block 数</th></tr>
{chapter_rows}
</table>
<p class="note">主线 4 大章 + 每日聊天支线（Daily_1-1 ~ Daily_2-4，含 TV/factory/hospital 特殊场景支线）。</p>
</div>

<h4>被跳转最多的剧情节点（汇聚点）</h4>
<table>
<tr><th>入度</th><th>Block 名称</th><th>path_id</th></tr>
{top_rows}
</table>

<h3>3.6 If 条件分支实例</h3>
<div class="card">
<p>98 个 If 命令中，一部分做<b>名字/密码文本匹配</b>（如检测玩家输入的密码、角色名），一部分做<b>布尔状态检查</b>：</p>
<table>
<tr><th>path_id</th><th>itemId</th><th>条件值（内嵌字符串）</th><th>引用变量</th></tr>
{if_rows}
</table>
<p class="note">例：path_id=9988 检测玩家输入的名字是否为「风信子/hyacinth/Hyacinth/HYACINTH」四种写法（大小写变体），是则进入专属分支；path_id=3536/5476 为角色名检测组（COSMOS/Aliya/Kane/Ryoko），对应"玩家假扮角色名"的彩蛋剧情。</p>
</div>

<h3>3.7 剧情分支如何导向不同结局</h3>
<div class="card">
<pre>玩家选择 ──┬──→ SetVariable(关键变量=true/false)   ← 选择被"记录"为变量
           │
           ├──→ PlayerChoice → targetBlock 跳转      ← 即时分支（对话树）
           │
           └──→ If(变量 == 值) → CallBlock(结局A/B/C) ← 延迟分支（结局判定）
                                    │
                 ConfigSpecialEnd(o2RunOutFlowchartName) ← 特殊死亡结局（氧气耗尽）
                 GetAchievement(END_1_IS_GET)          ← 结局成就解锁</pre>
<p><b>结局体系</b>：9 个结局相关 Block + 21 个 ConfigSpecialEnd（含氧气耗尽专属流程名 o2RunOut）。死亡结局由 <code>KaneDeath</code>、<code>oxygenok</code> 等生存变量在关键节点 If 判定触发；救援抉择（<code>samplesave/sitsaveboat/waitsave</code>）决定最终谁能上救生舱。</p>
</div>

<h2>四、总结</h2>
<div class="card">
<table>
<tr><th>分析目标</th><th>结论</th></tr>
<tr><td>引擎与文件组织</td><td>Unity Mono + Fungus 定制框架；resources.assets 存 8000+ 剧情对象，sharedassets0.assets 存 635KB 本地化文本</td></tr>
<tr><td>开发要素</td><td>Unity + Fungus（免费）+ 微信式聊天 UI + CSV 本地化表 + 立绘/表情差分美术 + 少量音频</td></tr>
<tr><td>分支系统</td><td>{S["blocks"]} Block / {S["choices"]} 选项 / {S["ifs"]} If 条件 / {S["variables"]} 变量构成有向图；即时分支（选项跳转）+ 延迟分支（变量累积→结局判定）双层结构</td></tr>
<tr><td>可复用性</td><td>Fungus 开源免费，CustomCommand 模式（48 个命令类）可直接借鉴扩展</td></tr>
</table>
</div>

<footer>
  分析工具：UnityPy 1.25.3（资源解析）· dnfile 0.18.0（.NET 元数据）· 自研 TypeTree/布局逆向脚本<br>
  数据文件：story_graph.json（完整剧情图）· if_objects_raw.json（If 原始数据）· TA_sharedassets0.assets_localization_2025_4_23.txt（全部剧本）
</footer>

</div>
</body>
</html>
"""

out_path = rf"{OUT}\Aliya游戏分析报告.html"
with open(out_path, "w", encoding="utf-8") as f:
    f.write(html_doc)
print(f"报告已生成: {out_path}")
print(f"大小: {len(html_doc)//1024} KB")
