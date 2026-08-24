# -*- coding: utf-8 -*-
"""用生成的 TypeTree 解析 MonoBehaviour 测试"""
import UnityPy, json, os, sys
sys.path.insert(0, r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis")
from build_typetree2 import Assembly, Layouter, DLLS

GAME = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data"

asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)
lay = Layouter(asms)

env = UnityPy.load(os.path.join(GAME, "resources.assets"))

# MonoScript path_id -> class name 映射（同文件内）
script_names = {}
gg = UnityPy.load(os.path.join(GAME, "globalgamemanagers.assets"))
gg_scripts = {}
for obj in gg.objects:
    if obj.type.name == 'MonoScript':
        d = obj.read()
        gg_scripts[(d.m_AssemblyName, d.m_Namespace, d.m_ClassName)] = obj.path_id

# resources.assets 里 MonoBehaviour 引用的 m_Script 是跨文件 PPtr (m_FileID 指向外部)
# 先收集前几个 MonoBehaviour 原始数据看 m_Script
count = 0
results = []
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    raw = obj.get_raw_data()
    # MonoBehaviour 头: m_GameObject PPtr(12), m_Enabled(1), pad, m_Script PPtr(12), m_Name(string)
    import struct
    go_file, go_path = struct.unpack('<iq', raw[0:12])
    enabled = raw[12]
    sc_file, sc_path = struct.unpack('<iq', raw[13:25])
    # name
    namelen = struct.unpack('<i', raw[25:29])[0]
    name = raw[29:29+namelen].decode('utf-8', 'replace') if namelen > 0 else ''
    print(f'path_id={obj.path_id} script_ptr(file={sc_file}, path={sc_path}) name={name!r} rawlen={len(raw)}')
    count += 1
    if count >= 5:
        break
