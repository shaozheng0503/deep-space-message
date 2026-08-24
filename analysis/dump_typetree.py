# -*- coding: utf-8 -*-
"""从 Assembly-CSharp.dll 提取序列化字段布局，生成 UnityPy typetree node JSON。
思路：
1. dnfile 解析 TypeDef / Field / MemberRef / TypeRef
2. Unity 序列化规则：public 字段 或 带 [SerializeField] private 字段会被序列化
3. 生成 UnityPy read_typetree 可用的 node 结构
"""
import dnfile, json, os, struct

DLL = r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp.dll"
OUT = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis\typetrees"
os.makedirs(OUT, exist_ok=True)

pe = dnfile.dnPE(DLL)
typedefs = list(pe.net.mdtables.TypeDef)

def s(x):
    return x if isinstance(x, str) else (x.value if hasattr(x, 'value') else str(x))

def get_type_name(td):
    return (s(td.TypeNamespace) + '.' + s(td.TypeName)).lstrip('.')

# ---------- 解码字段签名 ----------
# Field sig: 0x06 FIELD
class SigReader:
    def __init__(self, blob):
        self.b = blob
        self.i = 0
    def u1(self):
        v = self.b[self.i]; self.i += 1; return v
    def peek(self):
        return self.b[self.i]
    def compressed(self):
        first = self.u1()
        if first & 0x80 == 0:
            return first
        if first & 0xC0 == 0x80:
            return ((first & 0x3F) << 8) | self.u1()
        return ((first & 0x1F) << 24) | (self.u1() << 16) | (self.u1() << 8) | self.u1()

ELEMENT_TYPES = {
    0x01: ('void', None), 0x02: ('bool', 'bool'), 0x03: ('char', 'char'),
    0x04: ('int8', 'int8'), 0x05: ('uint8', 'uint8'), 0x06: ('int16', 'int16'),
    0x07: ('uint16', 'uint16'), 0x08: ('int32', 'int32'), 0x09: ('uint32', 'uint32'),
    0x0a: ('int64', 'int64'), 0x0b: ('uint64', 'uint64'), 0x0c: ('float32', 'float'),
    0x0d: ('float64', 'double'), 0x0e: ('string', 'string'),
    0x16: ('typedref', None), 0x18: ('intptr', 'int64'), 0x19: ('uintptr', 'uint64'),
    0x1C: ('object', 'map'), 0x1D: ('valuetype', None), 0x12: ('class', None),
    0x1F: ('array', None), 0x14: ('ptr', None), 0x1B: ('fnptr', None),
    0x45: ('genericinst', None), 0x15: ('var', None), 0x16: ('mvar', None),
    0x1E: ('cmod', None), 0x41: ('szarray', None),
}

class TypeNode:
    def __init__(self, kind, et=None, cls=None, arr=None):
        self.kind = kind  # prim/class/valuetype/szarray/array/generic
        self.et = et      # element type code
        self.cls = cls    # (typedef row or typeref row) resolved later
        self.arr = arr    # nested TypeNode for arrays
        self.gen = None   # (generic type node, [args])
    def __repr__(self):
        return f"<{self.kind} {self.et} {self.cls}>"

def parse_type(sr, tables):
    et = sr.u1()
    if et in (0x45,):  # GENERICINST
        sr.u1()  # CLASS/VALUETYPE
        gen_type = parse_type(sr, tables)
        cnt = sr.compressed()
        args = [parse_type(sr, tables) for _ in range(cnt)]
        n = TypeNode('genericinst')
        n.gen = (gen_type, args)
        return n
    if et == 0x1F:  # ARRAY
        n = TypeNode('array')
        n.arr = parse_type(sr, tables)
        # 跳过 shape
        rank = sr.compressed()
        sizes = sr.compressed()
        for _ in range(sizes): sr.compressed()
        lobounds = sr.compressed()
        for _ in range(lobounds): sr.compressed()
        return n
    if et == 0x41:  # SZARRAY
        n = TypeNode('szarray')
        n.arr = parse_type(sr, tables)
        return n
    if et in (0x1D, 0x12):  # VALUETYPE / CLASS
        coded = sr.compressed()
        token = tables.resolve_typedef_or_ref(coded)
        n = TypeNode('valuetype' if et == 0x1D else 'class')
        n.cls = token
        return n
    if et in ELEMENT_TYPES:
        name, tt = ELEMENT_TYPES[et]
        return TypeNode('prim', et=et)
    # 其他（var/mvar 等）跳过
    return TypeNode('unknown', et=et)

class Tables:
    def __init__(self, pe):
        self.pe = pe
        self.typedefs = list(pe.net.mdtables.TypeDef)
        self.typerefs = list(pe.net.mdtables.TypeRef)
        self.memberrefs = list(pe.net.mdtables.MemberRef)
    def resolve_typedef_or_ref(self, coded):
        """TypeDefOrRef coded token: 2 bits tag, rest index (row number, 1-based)"""
        tag = coded & 3
        idx = coded >> 2
        try:
            if tag == 0:  # TypeDef
                return ('td', self.typedefs[idx - 1])
            elif tag == 1:  # TypeRef
                return ('tr', self.typerefs[idx - 1])
        except Exception:
            pass
        return ('?', None)

tables = Tables(pe)

# ---------- 提取每个 TypeDef 的序列化字段 ----------
def get_fields_of(td):
    try:
        rows = td.FieldList
    except Exception:
        return []
    out = []
    for fr in rows:
        if fr.row is None:
            continue
        out.append(fr.row)
    return out

def is_serialized(field_row):
    """检查字段是否带 SerializeField/FormerlySerializedAs 之外的序列化特性"""
    pass

def field_sig(blob):
    sr = SigReader(blob)
    assert sr.u1() == 0x06, 'not field sig'
    return parse_type(sr, tables)

# TypeDef index (1-based) for lookups
results = {}
for ti, td in enumerate(typedefs):
    name = get_type_name(td)
    # 检测 Serializable 特性（简化：Unity 要求 struct 或 [System.Serializable] class）
    fields = []
    try:
        flds = get_fields_of(td)
    except Exception:
        flds = []
    for fr in flds:
        try:
            sig = field_sig(fr.Signature)
        except Exception:
            continue
        fields.append({
            'name': s(fr.Name),
            'access': fr.Flags().value if hasattr(fr, 'Flags') else 0,
            'type': sig,
        })
    results[name] = fields

# 保存原始信息
def enc(tn):
    if isinstance(tn, TypeNode):
        return {'kind': tn.kind, 'et': tn.et, 'cls': None, 'gen': None}
    return None

print(f"共解析 TypeDef: {len(typedefs)}")
print(f"共解析 Field: {sum(len(v) for v in results.values())}")
# 打印关心的类的字段
for cn in ['Flowchart', 'Block', 'CustomCommand.If', 'CustomCommand.PlayerChoice',
           'CustomCommand.AliyaMessage', 'CustomCommand.Else', 'CustomCommand.EndIf',
           'Fungus.Variable', 'Fungus.VariableCondition', 'LuaStore']:
    if cn in results:
        print(f"\n== {cn} ==")
        for f in results[cn]:
            print('  ', f['name'], f['type'])
