# 深空来信 · Aliya 游戏逆向分析与自制太空聊天游戏

> 从一款 Unity + Fungus 框架的 Steam 游戏《Aliya》出发，完成**二进制序列化布局逆向 → 剧情图提取 → 分支审查 → 独立游戏开发**的全链路工程。

## 项目包含什么

```
.
├── 深空来信-太空聊天游戏.html      # 🎮 最终交付的自制游戏（单文件，双击即玩）
├── Aliya游戏分析报告.html          # 📊 游戏文件结构 / 开发要素 / 分支系统分析报告
├── Aliya对话流程审查报告.html      # 🌐 交互式分支图 + 层级化对话树 + 异常检测报告
├── LICENSE                          # MIT 开源协议
├── .gitignore
└── analysis/                        # 逆向工程全部脚本与提取数据
    ├── final_extract3.py            #   核心提取脚本（Block/Command/If/Choice 全类型）
    ├── build_dialog_graph.py        #   Block.commandList 精确解析 → 对话图构建
    ├── analyze_graph.py             #   BFS 可达性 / Tarjan SCC / 关键路径分析
    ├── gen_report.py                #   生成游戏分析报告
    ├── gen_flow_report.py           #   生成交互式流程审查报告
    ├── story_graph.json             #   完整剧情图数据（1677 Block / 1579 Choice / 98 If）
    ├── dialog_graph.json            #   5520 条命令序列 + 2450 条边
    ├── graph_analysis.json          #   图分析结果（可达性 / 死端 / 循环 / 关键路径）
    ├── tree_export.json             #   层级化对话树导出
    └── ...                          #   其他辅助/调试脚本
```

## 核心成果

### 1. 逆向分析

对 `H:\SteamLibrary\steamapps\common\Aliya` 中的 Unity 资源文件进行了完整逆向：

| 维度 | 结果 |
|------|------|
| 游戏引擎 | Unity + Fungus 对话框架（定制 fork） |
| Block 数量 | 1677 个剧情块 |
| Choice 数量 | 1579 个玩家选择（100% 目标关联） |
| If/Else/EndIf | 98 / 27 / 98（配对 100% 正确） |
| CallBlock | 857 个（100% 目标关联） |
| Variable | 184 个游戏变量 |
| 可达 Block | 1448 / 1677 |
| 死端分支 | 63 个 |
| 循环（SCC） | 10 个强连通分量 |
| 关键路径 | 36 层深度 |

**关键技术突破**：
- 该 Fungus fork 的 `Command` 基类只序列化 `itemId(4B) + indent(4B)`，其余字段全部 `NonSerialized`
- 使用 `dnfile 0.18.0` 读取 .NET 程序集的 `NonSerialized` 属性，精确定位每个字段是否参与序列化
- 使用 `UnityPy 1.25.3` 的 `obj.get_raw_data()` 访问 MonoBehaviour 原始字节流
- 按 `Block → commandList(count + N×PPtr)` 布局逐块解析，还原完整的命令执行顺序

### 2. 自制游戏：深空来信

基于逆向分析获得的游戏机制理解，独立设计并实现了一款太空救援聊天叙事游戏。

**玩法**：你通过聊天软件与深空空间站幸存者"苏芮 SR-7"通信，在氧气耗尽前做出选择，推动剧情走向不同结局。

| 特性 | 内容 |
|------|------|
| 技术栈 | 纯 HTML/CSS/JS 单文件，零依赖 |
| 架构 | 6 模块：CONFIG / STORY / V / ENGINE / UI / GAMEFLOW |
| 命令系统 | 10 种：msg / wait / choice / if / goto / set / time / hr / sys / end |
| 难度 | 简单 / 普通 / 困难（氧耗速率与结局阈值不同） |
| 结局 | 4 个：真结局 / 牺牲 / 普通 / 氧气耗尽 |
| 计分 | S / A / B / C 评级 + 7 个成就 |
| 资源系统 | 氧气 / 心率 / 好感度三资源条 |
| 规模 | 35 Block / 166 命令 / 16 变量，全部可达、零死块 |

**怎么玩**：直接用浏览器打开 `深空来信-太空聊天游戏.html` 即可，无需安装任何东西。

## 技术栈

| 工具 | 用途 |
|------|------|
| UnityPy 1.25.3 | 加载 .assets 文件、读取 MonoBehaviour 原始数据 |
| dnfile 0.18.0 | 读取 .NET 程序集元数据（TypeDef / FieldList / CustomAttribute） |
| Python 3.13 | 逆向分析脚本 |
| ECharts 5.4.3 | 交互式力导向分支图可视化 |
| 原生 JS | 游戏引擎实现（零依赖） |

## 如何使用

### 查看分析报告
直接用浏览器打开两个 HTML 报告文件即可（ECharts 分支图需联网加载 CDN）。

### 运行游戏
直接用浏览器打开 `深空来信-太空聊天游戏.html`。

### 复现逆向分析
```bash
pip install UnityPy dnfile
# 将游戏 .assets 文件放入指定路径后运行
python analysis/final_extract3.py
python analysis/build_dialog_graph.py
python analysis/analyze_graph.py
python analysis/gen_report.py
python analysis/gen_flow_report.py
```

## 项目结构说明

- **`analysis/`** 目录包含完整的逆向工程工具链。脚本按功能分为：
  - `final_extract*.py` — 从 MonoBehaviour 字节流提取所有命令
  - `build_dialog_graph.py` — 构建 Block 级对话图
  - `analyze_graph.py` — 图论分析（可达性/循环/关键路径）
  - `gen_*.py` — 生成 HTML 报告
  - `check_*.py` / `dbg*.py` / `verify_*.py` — 辅助验证与调试脚本
  - `*.json` — 各阶段提取的结构化数据

## License

[MIT](LICENSE) — 随意使用、修改、分发。
