# -*- coding: utf-8 -*-
"""从 Assembly-CSharp.dll + Fungus.dll 生成 Unity 序列化 TypeTree，
然后解析 resources.assets / sharedassets0.assets 里全部 MonoBehaviour 的剧情数据。

Unity 序列化规则:
- public 实例字段 或 [SerializeField] private 字段
- 基类字段排在前面
- string -> string (长度前缀)
- List<T> -> vector (Array + size + data)
- class/struct -> 递归嵌套 (需要 [Serializable])
- PPtr<Object> -> PPtr (m_FileID int, m_PathID int64)
"""
import dnfile, json, os, sys, struct

sys.setrecursionlimit(10000)

DLLS = [
    r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp.dll",
    r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Fungus.dll",
    r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp-firstpass.dll",
]
OUTDIR = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"

# ============ Part 1: CLR 元数据解析 ============
class SigReader:
    def __init__(self, blob):
        self.b = blob
        self.i = 0
    def u1(self):
        v = self.b[self.i]; self.i += 1; return v
    def compressed(self):
        first = self.u1()
        if first & 0x80 == 0:
            return first
        if first & 0xC0 == 0x80:
            return ((first & 0x3F) << 8) | self.u1()
        return ((first & 0x1F) << 24) | (self.u1() << 16) | (self.u1() << 8) | self.u1()

# 简单类型: il type -> unity typetree type
PRIM = {
    0x02: 'bool', 0x03: 'char', 0x04: 'int8', 0x05: 'uint8', 0x06: 'int16',
    0x07: 'uint16', 0x08: 'int32', 0x09: 'uint32', 0x0a: 'int64', 0x0b: 'uint64',
    0x0c: 'float', 0x0d: 'double', 0x0e: 'string',
}

class T:
    """解析后的字段类型"""
    def __init__(self, kind, et=None, ref=None, arr=None, gen=None):
        self.kind = kind      # prim / class / valuetype / szarray / genericinst / unknown
        self.et = et          # element type code (prim)
        self.ref = ref        # (asm, ns, name) 类引用
        self.arr = arr        # 元素类型
        self.gen = gen        # (genericdef, [args])
    def unity(self):
        if self.kind == 'prim':
            return PRIM.get(self.et, 'map')
        return 'map'
    def __repr__(self):
        if self.kind == 'prim':
            return f"prim:{PRIM.get(self.et, self.et)}"
        if self.kind == 'class' or self.kind == 'valuetype':
            return f"{self.kind}:{self.ref}"
        if self.kind == 'szarray':
            return f"{self.arr}[]"
        if self.kind == 'genericinst':
            return f"gen:{self.gen}"
        return 'unknown'

class Assembly:
    def __init__(self, path):
        self.path = path
        self.pe = dnfile.dnPE(path)
        self.types = {}        # full name -> {fields, base, kind}
        self._parse()

    def _parse(self):
        pe = self.pe
        tds = list(pe.net.mdtables.TypeDef)
        self.tds = tds
        # TypeDef row -> full name
        for td in tds:
            ns = td.TypeNamespace if isinstance(td.TypeNamespace, str) else ''
            nm = td.TypeName if isinstance(td.TypeName, str) else ''
            full = (ns + '.' + nm).lstrip('.')
            # 解析基类 (Extends coded index)
            base = None
            try:
                ext = td.Extends
                if ext is not None and ext.row is not None:
                    brow = ext.row
                    bns = brow.TypeNamespace if hasattr(brow, 'TypeNamespace') else ''
                    bnm = brow.TypeName if hasattr(brow, 'TypeName') else ''
                    # TypeRef rows
                    bns = bns if isinstance(bns, str) else ''
                    bnm = bnm if isinstance(bnm, str) else ''
                    base = (bns + '.' + bnm).lstrip('.')
            except Exception:
                pass
            # 字段
            fields = []
            try:
                for item in td.FieldList:
                    fr = item.row
                    if fr is None:
                        continue
                    sig = fr.Signature
                    sig = bytes(sig.value) if hasattr(sig, 'value') else bytes(sig)
                    fields.append((fr.Name if isinstance(fr.Name, str) else str(fr.Name), sig))
            except Exception:
                pass
            self.types[full] = {'base': base, 'fields': fields}

    def parse_sig(self, blob):
        sr = SigReader(blob)
        if sr.u1() != 0x06:
            return T('unknown')
        return self._parse_type(sr)

    def _parse_type(self, sr):
        et = sr.u1()
        if et == 0x45:  # GENERICINST
            sr.u1()
            outer = self._parse_type(sr)
            cnt = sr.compressed()
            args = [self._parse_type(sr) for _ in range(cnt)]
            n = T('genericinst'); n.gen = (outer, args)
            return n
        if et == 0x1F:  # ARRAY
            n = T('array')
            n.arr = self._parse_type(sr)
            rank = sr.compressed()
            n.rank = rank
            sizes = sr.compressed()
            for _ in range(sizes): sr.compressed()
            lob = sr.compressed()
            for _ in range(lob): sr.compressed()
            return n
        if et == 0x41:  # SZARRAY
            n = T('szarray'); n.arr = self._parse_type(sr)
            return n
        if et in (0x1D, 0x12):  # VALUETYPE / CLASS
            coded = sr.compressed()
            tag = coded & 3
            idx = coded >> 2
            ref = None
            try:
                if tag == 0:
                    td = self.tds[idx - 1]
                    ns = td.TypeNamespace if isinstance(td.TypeNamespace, str) else ''
                    nm = td.TypeName if isinstance(td.TypeName, str) else ''
                    ref = (ns + '.' + nm).lstrip('.')
                elif tag == 1:
                    tr = pe_ref = self.pe.net.mdtables.TypeRef
                    row = list(tr)[idx - 1]
                    ns = row.TypeNamespace if isinstance(row.TypeNamespace, str) else ''
                    nm = row.TypeName if isinstance(row.TypeName, str) else ''
                    ref = (ns + '.' + nm).lstrip('.')
            except Exception:
                ref = None
            return T('class' if et == 0x12 else 'valuetype', ref=ref)
        if et in PRIM:
            return T('prim', et=et)
        return T('unknown', et=et)

# ============ Part 2: 构建序列化 TypeTree ============
class Layouter:
    """根据多个程序集构建 Unity 序列化布局"""
    def __init__(self, assemblies):
        self.asms = assemblies
        # 查找类型: 优先当前程序集，然后其他
        self.type_cache = {}
        self._known_enums = None

    def find_type(self, name):
        for asm in self.asms:
            if name in asm.types:
                return asm, name
        return None, None

    def is_enum(self, name):
        # 简化：通过 dnfile TypeDef flags 判断
        for asm in self.asms:
            for i, td in enumerate(asm.tds):
                ns = td.TypeNamespace if isinstance(td.TypeNamespace, str) else ''
                nm = td.TypeName if isinstance(td.TypeName, str) else ''
                full = (ns + '.' + nm).lstrip('.')
                if full == name:
                    return False  # 需要检查 flags
        return False

    def build_node(self, name, level=0, in_list=False):
        """为一个类名构建 typetree 节点（不含根节点包装）"""
        node = self._build_class_node(name, level)
        return node

    def _prim_node(self, unity_type, name, level):
        return {'m_Level': level, 'm_Type': unity_type, 'm_Name': name, 'm_ByteSize': 0, 'm_Version': 0}

    def _vector_node(self, elem_builder, name, level):
        # name -> Array (size + elements)
        arr_node = {'m_Level': level + 1, 'm_Type': 'Array', 'm_Name': 'Array', 'm_ByteSize': 0, 'm_Version': 0}
        size_node = {'m_Level': level + 2, 'm_Type': 'int', 'm_Name': 'size', 'm_ByteSize': 0, 'm_Version': 0}
        elem = elem_builder(level + 2)
        arr_node['m_Children'] = [size_node, elem]
        return {'m_Level': level, 'm_Type': name, 'm_Name': name, 'm_ByteSize': 0, 'm_Version': 0, 'm_Children': [arr_node]}

    def _build_class_node(self, name, level):
        # 返回该类的字段节点列表
        asm, tname = self.find_type(name)
        if asm is None:
            return None
        info = asm.types[tname]
        nodes = []
        # 基类字段在前
        chain = [tname]
        base = info['base']
        seen = set()
        order = []
        cur = tname
        while True:
            asm2, cur2 = self.find_type(cur)
            if asm2 is None:
                break
            order.append((asm2, cur2))
            b = asm2.types[cur2]['base']
            if not b or b in seen or b.startswith('System.') and b not in ('System.Attribute',):
                break
            seen.add(b)
            cur = b
        # order = [子类 -> ..., 基类]
        for asm2, cur2 in order:
            for fname, sig in asm2.types[cur2]['fields']:
                tnode = self._field_node(fname, sig, asm2, level)
                if tnode is not None:
                    nodes.append(tnode)
        return nodes

    def _field_node(self, fname, sig, asm, level):
        """构建一个序列化字段的节点"""
        t = asm.parse_sig(sig)
        return self._tnode_for(t, fname, level)

    def _tnode_for(self, t, fname, level):
        if t.kind == 'prim':
            return self._prim_node(t.unity(), fname, level)
        if t.kind == 'szarray':
            def elem(level):
                return self._tnode_for(t.arr, 'data', level)
            return self._vector_node(lambda lv: self._tnode_for(t.arr, 'data', lv), fname, level)
        if t.kind in ('class', 'valuetype'):
            ref = t.ref
            if ref is None:
                return None
            # Unity 引擎类型特判
            if ref.startswith('UnityEngine.'):
                return self._unity_type_node(ref, fname, level)
            # 其他程序集的 class 默认按 PPtr 处理（Unity 引用类型）
            # Fungus/游戏对象在场景中 → PPtr
            return self._pptr_node(fname, level)
        if t.kind == 'genericinst':
            outer = t.gen[0]
            args = t.gen[1]
            if outer.ref in ('System.Collections.Generic.List`1',):
                elem_t = args[0]
                return self._vector_node(lambda lv: self._tnode_for(elem_t, 'data', lv), fname, level)
            return None
        return None

    def _pptr_node(self, fname, level):
        n = {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
        f = {'m_Level': level+1, 'm_Type': 'int', 'm_Name': 'm_FileID', 'm_ByteSize': 0, 'm_Version': 0}
        p = {'m_Level': level+1, 'm_Type': 'SInt64', 'm_Name': 'm_PathID', 'm_ByteSize': 0, 'm_Version': 0}
        n['m_Children'] = [f, p]
        return n

    def _unity_type_node(self, ref, fname, level):
        if ref in ('UnityEngine.GameObject', 'UnityEngine.Sprite', 'UnityEngine.Texture2D',
                   'UnityEngine.AudioClip', 'UnityEngine.Material', 'UnityEngine.Object',
                   'UnityEngine.AudioSource', 'UnityEngine.Transform'):
            return self._pptr_node(fname, level)
        if ref == 'UnityEngine.Vector2':
            n = {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
            n['m_Children'] = [
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0}]
            return n
        if ref == 'UnityEngine.Vector3':
            n = {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
            n['m_Children'] = [
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'z', 'm_ByteSize': 0, 'm_Version': 0}]
            return n
        if ref == 'UnityEngine.Color':
            n = {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
            n['m_Children'] = [
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'r', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'g', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'b', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'a', 'm_ByteSize': 0, 'm_Version': 0}]
            return n
        return self._pptr_node(fname, level)

if __name__ == '__main__':
    for dll in DLLS:
        print('loading', dll)
        a = Assembly(dll)
        print('  types:', len(a.types))
        for cn in ['Flowchart', 'Block', 'CustomCommand.If', 'CustomCommand.PlayerChoice']:
            if cn in a.types:
                print(f"  {cn}: fields={len(a.types[cn]['fields'])} base={a.types[cn]['base']}")
