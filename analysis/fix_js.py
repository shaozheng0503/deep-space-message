# -*- coding: utf-8 -*-
"""修复报告 JS 变量声明顺序（const 在 option 之后才声明会报错）"""
import re

path = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\Aliya对话流程审查报告.html"
with open(path, encoding="utf-8") as f:
    h = f.read()

# 提取三行声明（含多行 JSON 的情况用非贪婪到行尾分号+换行）
m_cats = re.search(r"const graphDataCats = .+?;\n", h, re.S)
m_data = re.search(r"const graphData = .+?;\n", h, re.S)
m_links = re.search(r"const graphLinks = .+?;\n", h, re.S)
m_colors = re.search(r"const catColors = .+?;\n", h, re.S)

if not all([m_cats, m_data, m_links, m_colors]):
    print("未找到全部声明，退出")
    raise SystemExit(1)

cats_line, data_line, links_line, colors_line = (
    m_cats.group(0), m_data.group(0), m_links.group(0), m_colors.group(0))

# 从原位置删除
for line in (cats_line, colors_line, data_line, links_line):
    h = h.replace(line, "")

# 插入到 const chart 之前（顺序: cats → colors → data → links）
insert = cats_line + colors_line + data_line + links_line
h = h.replace("const chart = echarts.init", insert + "const chart = echarts.init")

with open(path, "w", encoding="utf-8") as f:
    f.write(h)
print("JS 声明顺序已修复")
