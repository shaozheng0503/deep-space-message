# -*- coding: utf-8 -*-
"""检查 Assembly-CSharp.dll 中 CustomCommand 命名空间的类型继承链与字段"""
import dnfile

DLL = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp.dll"
pe = dnfile.dnPE(DLL)
mdt = pe.net.mdtables

# CustomAttribute 映射
attr_map = {}
for ca in mdt.CustomAttribute.rows:
    try:
        parent = ca.Parent
        table_name = str(parent.table.name)
        row = int(parent.row_index)
        tname = None
        if ca.Type is not None and ca.Type.row is not None:
            cls = ca.Type.row.Class
            if cls is not None and cls.row is not None:
                tname = str(cls.row.TypeName)
        attr_map.setdefault((table_name, row), set()).add(tname or "?")
    except Exception:
        continue

# 找 CustomCommand 命名空间的全部类型
cc_types = {}
for i, td in enumerate(mdt.TypeDef.rows):
    ns = str(td.TypeNamespace) if td.TypeNamespace else ""
    name = str(td.TypeName) if td.TypeName else ""
    if ns == "CustomCommand":
        cc_types[name] = (i + 1, td)

print(f"CustomCommand 命名空间类型数: {len(cc_types)}")
print(", ".join(sorted(cc_types.keys())))

# TypeRef 解析辅助：获取基类全名
def get_base(td):
    try:
        ec = td.Extends
        if ec is None or ec.row is None:
            return None
        r = ec.row
        # TypeRef 或 TypeDef
        if hasattr(r, "TypeNamespace") and hasattr(r, "TypeName"):
            ns = str(r.TypeNamespace) if r.TypeNamespace else ""
            return f"{ns}.{r.TypeName}" if ns else str(r.TypeName)
        return str(r)
    except Exception as e:
        return f"<err {e}>"

FOCUS = ["If", "Else", "EndIf", "PlayerChoice", "Command", "AliyaCommand",
         "InvisibleChoice", "CallBlock", "ConfigSpecialEnd", "SetVariable",
         "AliyaMessage", "Block", "Flowchart"]

for name in FOCUS:
    if name not in cc_types:
        # 也检查非 CustomCommand 命名空间（全局）
        for i, td in enumerate(mdt.TypeDef.rows):
            ns = str(td.TypeNamespace) if td.TypeNamespace else ""
            n2 = str(td.TypeName) if td.TypeName else ""
            if n2 == name and ns in ("", "Fungus", "CustomCommand"):
                cc_types[name] = (i + 1, td)
                print(f"(补充) {ns}.{name} -> row {i+1}, base={get_base(td)}")
                break

print("\n=== 字段详情 ===")
for name in ["Command", "AliyaCommand", "If", "PlayerChoice", "Else", "EndIf",
             "InvisibleChoice", "ConfigSpecialEnd", "CallBlock", "SetVariable", "Block"]:
    if name not in cc_types:
        print(f"\n--- {name}: 不存在 ---")
        continue
    idx, td = cc_types[name]
    ns = str(td.TypeNamespace) if td.TypeNamespace else ""
    print(f"\n===== [{idx}] {ns}.{name} extends {get_base(td)} =====")
    for fl_idx in td.FieldList:
        try:
            fld = fl_idx.row
            fi = fl_idx.row_index
        except Exception:
            continue
        if fld is None:
            continue
        fname = str(fld.Name)
        attrs = attr_map.get(("Field", fi), set())
        sig = bytes(fld.Signature.value) if fld.Signature is not None else b""
        tags = []
        if "NonSerialized" in attrs: tags.append("NonSerialized")
        if "SerializeField" in attrs: tags.append("SerializeField")
        if "HideInInspector" in attrs: tags.append("HideInInspector")
        print(f"    [{fi:5d}] {fname:40s} sig={sig.hex():28s} {','.join(tags) if tags else '-'}")
