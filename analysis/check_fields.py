# -*- coding: utf-8 -*-
"""用 dnfile 检查 Fungus 关键类型的字段与 NonSerialized attribute，
确定 AnyVariableData / AnyVariableAndDataPair / ConditionExpression / *Data
的真实序列化字段集。"""
import dnfile
from dnfile.enums import MetadataTables

DLL = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Fungus.dll"
pe = dnfile.dnPE(DLL)

mdt = pe.net.mdtables

# ---- 辅助：读取 TypeDef ----
def typedefs():
    for i, td in enumerate(mdt.TypeDef.rows):
        yield i + 1, td

# ---- 辅助：解析字段的 custom attributes 是否含 NonSerialized ----
# CustomAttribute 表: Parent(coded HasCustomAttribute) -> Type(coded CustomAttributeType)
def build_attr_map():
    """返回 { (table_id, row_index): set(attribute_type_names) }"""
    amap = {}
    for ca in mdt.CustomAttribute.rows:
        parent = ca.Parent
        # HasCustomAttribute coded token
        try:
            table_name = parent.table.name if hasattr(parent, 'table') else None
            row = parent.row_index if hasattr(parent, 'row_index') else None
        except Exception:
            continue
        if table_name is None or row is None:
            continue
        # attribute type name
        tname = None
        try:
            ctor = ca.Type
            if ctor is not None and ctor.row is not None:
                # MemberRefParent -> TypeRef or TypeDef
                cls = ctor.row.Class
                if cls is not None and cls.row is not None:
                    tname = str(cls.row.TypeName)
        except Exception:
            pass
        amap.setdefault((str(table_name), int(row)), set()).add(tname or "?")
    return amap

attr_map = build_attr_map()
print(f"CustomAttribute 条目类型数: {len(attr_map)}")

# ---- 目标类型 ----
TARGETS = {
    "AnyVariableData", "AnyVariableAndDataPair", "ConditionExpression",
    "If", "Condition", "Command", "VariableData", "VariableDataBase",
}

found = {}
for idx, td in typedefs():
    ns = str(td.TypeNamespace) if td.TypeNamespace else ""
    name = str(td.TypeName) if td.TypeName else ""
    if name in TARGETS or name.endswith("Data") or "VariableData" in name or name in ("IfStruct",):
        found[(ns, name)] = (idx, td)

print("\n=== 找到的相关类型 ===")
for (ns, name), (idx, td) in sorted(found.items()):
    print(f"  [{idx}] {ns}.{name}")

# ---- 打印目标类型的字段 + 序列化属性 ----
FOCUS = ["AnyVariableData", "AnyVariableAndDataPair", "ConditionExpression", "If", "Command", "IfStruct"]
for (ns, name), (idx, td) in sorted(found.items(), key=lambda x: x[0][1]):
    if name not in FOCUS and "Data" not in name:
        continue
    print(f"\n===== {ns}.{name} (TypeDef row {idx}) =====")
    fld_start = td.FieldList.row_index if hasattr(td.FieldList, "row_index") else None
    if fld_start is None:
        continue
    # 字段列表范围到下一个 TypeDef 的 FieldList 或表尾
    if idx < len(mdt.TypeDef.rows):
        fld_end = mdt.TypeDef.rows[idx].FieldList.row_index
    else:
        fld_end = len(mdt.Field.rows) + 1
    for fi in range(fld_start, fld_end):
        if fi > len(mdt.Field.rows):
            break
        fld = mdt.Field.rows[fi - 1]
        fname = str(fld.Name)
        flags = fld.Flags
        attrs = attr_map.get(("Field", fi), set())
        # Field flags: NotSerialized bit? .NET FieldAttributes
        # 0x0040 = Static, NonSerialized 不在 flags 里，是 attribute
        static = bool(flags.value & 0x0010) if hasattr(flags, 'value') else "?"
        nonser = "NonSerialized" in {a for a in attrs if a}
        ser_hint = "NO-SERIALIZE" if (nonser or static is True) else "serialize?"
        print(f"    field[{fi}] {fname:32s} attrs={sorted(attrs) if attrs else '-'} {ser_hint}")
