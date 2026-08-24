# -*- coding: utf-8 -*-
"""正确读取 AnyVariableData 等类型的字段 + NonSerialized 属性"""
import dnfile

DLL = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Fungus.dll"
pe = dnfile.dnPE(DLL)
mdt = pe.net.mdtables

# CustomAttribute 映射: {('Field', row_idx): {attr_type_names}}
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

FOCUS = {"AnyVariableData", "AnyVariableAndDataPair", "ConditionExpression",
         "If", "Command", "Condition", "BooleanData", "IntegerData",
         "FloatData", "StringData", "VariableDataBase", "VariableData",
         "IfStruct", "Variable", "VariableCondition"}

for i, td in enumerate(mdt.TypeDef.rows):
    name = str(td.TypeName) if td.TypeName else ""
    ns = str(td.TypeNamespace) if td.TypeNamespace else ""
    if name not in FOCUS:
        continue
    print(f"\n===== [{i+1}] {ns}.{name} =====")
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
        nonser = "NonSerialized" in attrs
        static = None
        try:
            static = bool(fld.Flags.value & 0x0010)
        except Exception:
            pass
        tag = []
        if nonser: tag.append("NonSerialized")
        if static: tag.append("static")
        if not tag: tag.append("SERIALIZED")
        print(f"    [{fi:4d}] {fname:35s} sig={sig.hex():24s} {','.join(tag)}")
