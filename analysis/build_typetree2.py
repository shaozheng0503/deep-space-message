# -*- coding: utf-8 -*-
"""完整的 TypeTree 生成器 v2：
1. dnfile 解析 3 个程序集的所有 TypeDef / Field / 签名
2. 按 Unity 序列化规则生成 typetree nodes
3. 保存为 JSON，供 UnityPy read_typetree(nodes=...) 使用
"""
import dnfile, json, os, sys

sys.setrecursionlimit(10000)

DLLS = {
    'csharp': r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp.dll",
    'fungus': r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Fungus.dll",
    'firstpass': r"H:\SteamLibrary\steamapps\common\Aliya\Aliya_Data\Managed\Assembly-CSharp-firstpass.dll",
}
OUTDIR = r"C:\Users\huangshaozheng\WorkBuddy\2026-08-23-19-57-29\analysis"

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

PRIM = {
    0x02: 'bool', 0x03: 'char', 0x04: 'int8', 0x05: 'uint8', 0x06: 'int16',
    0x07: 'uint16', 0x08: 'int32', 0x09: 'uint32', 0x0a: 'int64', 0x0b: 'uint64',
    0x0c: 'float', 0x0d: 'double', 0x0e: 'string',
}

class T:
    def __init__(self, kind, et=None, ref=None, arr=None, gen=None):
        self.kind = kind
        self.et = et
        self.ref = ref
        self.arr = arr
        self.gen = gen
    def __repr__(self):
        return f"<{self.kind} {self.ref if self.ref else self.et}>"

class Assembly:
    def __init__(self, path):
        self.pe = dnfile.dnPE(path)
        self.types = {}
        self.enum_types = set()
        self.tds = list(self.pe.net.mdtables.TypeDef)
        self.typerefs = list(self.pe.net.mdtables.TypeRef)
        for td in self.tds:
            full = (str(td.TypeNamespace) + '.' + str(td.TypeName)).lstrip('.')
            base = None
            try:
                ext = td.Extends
                if ext is not None and ext.row is not None:
                    brow = ext.row
                    # Extends 指向 TypeDef 或 TypeRef
                    bns = str(getattr(brow, 'TypeNamespace', '') or '')
                    bnm = str(getattr(brow, 'TypeName', '') or '')
                    base = (bns + '.' + bnm).lstrip('.')
            except Exception:
                pass
            fields = []
            try:
                for item in td.FieldList:
                    fr = item.row
                    if fr is None:
                        continue
                    sig = fr.Signature
                    sig = bytes(sig.value) if hasattr(sig, 'value') else bytes(sig)
                    fields.append((str(fr.Name), sig))
            except Exception:
                pass
            self.types[full] = {'base': base, 'fields': fields}
            # enum 检测: base 是 System.Enum
            if base == 'System.Enum':
                self.enum_types.add(full)

    def parse_field_sig(self, blob):
        sr = SigReader(blob)
        if sr.u1() != 0x06:
            return T('unknown')
        return self._parse_type(sr)

    def _parse_type(self, sr):
        et = sr.u1()
        if et == 0x15:  # GENERICINST: CLASS/VALUETYPE, TypeDefOrRef, argcount, args
            kind_marker = sr.u1()  # 0x12 CLASS 或 0x11 VALUETYPE
            coded = sr.compressed()
            tag = coded & 3
            idx = coded >> 2
            outer_ref = None
            try:
                if tag == 0:
                    td = self.tds[idx - 1]
                    outer_ref = (str(td.TypeNamespace) + '.' + str(td.TypeName)).lstrip('.')
                elif tag == 1:
                    tr = self.typerefs[idx - 1]
                    outer_ref = (str(tr.TypeNamespace) + '.' + str(tr.TypeName)).lstrip('.')
            except Exception:
                outer_ref = None
            outer = T('class' if kind_marker == 0x12 else 'valuetype', ref=outer_ref)
            cnt = sr.compressed()
            args = [self._parse_type(sr) for _ in range(cnt)]
            n = T('genericinst'); n.gen = (outer, args)
            return n
        if et == 0x14:  # ARRAY
            n = T('array'); n.arr = self._parse_type(sr)
            rank = sr.compressed()
            sizes = sr.compressed()
            for _ in range(sizes): sr.compressed()
            lob = sr.compressed()
            for _ in range(lob): sr.compressed()
            return n
        if et == 0x1D:  # SZARRAY
            n = T('szarray'); n.arr = self._parse_type(sr)
            return n
        if et in (0x11, 0x12):  # VALUETYPE / CLASS
            coded = sr.compressed()
            tag = coded & 3
            idx = coded >> 2
            ref = None
            try:
                if tag == 0:  # TypeDef
                    td = self.tds[idx - 1]
                    ref = (str(td.TypeNamespace) + '.' + str(td.TypeName)).lstrip('.')
                elif tag == 1:  # TypeRef
                    tr = self.typerefs[idx - 1]
                    ref = (str(tr.TypeNamespace) + '.' + str(tr.TypeName)).lstrip('.')
            except Exception:
                ref = None
            return T('class' if et == 0x12 else 'valuetype', ref=ref)
        if et in PRIM:
            return T('prim', et=et)
        return T('unknown', et=et)

# ============ TypeTree 构建 ============
class Layouter:
    def __init__(self, asms):
        self.asms = asms  # dict name -> Assembly
        # 全类型索引（跨程序集去重，游戏代码优先）
        self.index = {}
        for aname in ['csharp', 'fungus', 'firstpass']:
            a = self.asms.get(aname)
            if not a:
                continue
            for full, info in a.types.items():
                if full not in self.index:
                    self.index[full] = (aname, full)
        # 防循环展开栈
        self._expanding = set()
        self._depth = 0
        self._max_depth = 6

    def find(self, name):
        return self.index.get(name)

    def build_mono_nodes(self, class_name):
        """构建 MonoBehaviour 完整节点列表（含 GameObject 头）"""
        children = self._class_fields(class_name, 1)
        if children is None:
            return None
        root = {
            'm_Level': 0, 'm_Type': 'MonoBehaviour', 'm_Name': 'MonoBehaviour',
            'm_ByteSize': 0, 'm_Version': 0,
            'm_Children': [
                {'m_Level': 1, 'm_Type': 'GameObject', 'm_Name': 'm_GameObject', 'm_ByteSize': 0, 'm_Version': 0,
                 'm_Children': [
                     {'m_Level': 2, 'm_Type': 'int', 'm_Name': 'm_FileID', 'm_ByteSize': 0, 'm_Version': 0},
                     {'m_Level': 2, 'm_Type': 'SInt64', 'm_Name': 'm_PathID', 'm_ByteSize': 0, 'm_Version': 0}]},
                {'m_Level': 1, 'm_Type': 'bool', 'm_Name': 'm_Enabled', 'm_ByteSize': 0, 'm_Version': 0},
                {'m_Level': 1, 'm_Type': 'MonoScript', 'm_Name': 'm_Script', 'm_ByteSize': 0, 'm_Version': 0,
                 'm_Children': [
                     {'m_Level': 2, 'm_Type': 'int', 'm_Name': 'm_FileID', 'm_ByteSize': 0, 'm_Version': 0},
                     {'m_Level': 2, 'm_Type': 'SInt64', 'm_Name': 'm_PathID', 'm_ByteSize': 0, 'm_Version': 0}]},
                {'m_Level': 1, 'm_Type': 'string', 'm_Name': 'm_Name', 'm_ByteSize': 0, 'm_Version': 0},
            ] + children
        }
        return root

    def _class_fields(self, class_name, level):
        """返回类的序列化字段节点列表（沿基类链），找不到类返回 None"""
        # 防循环：正在展开的类型不再展开（引用型字段本来就是 PPtr）
        if class_name in self._expanding or self._depth >= self._max_depth:
            return None
        entry = self.find(class_name)
        if entry is None:
            return None
        self._expanding.add(class_name)
        self._depth += 1
        try:
            return self._class_fields_inner(class_name, level)
        finally:
            self._expanding.discard(class_name)
            self._depth -= 1

    def _class_fields_inner(self, class_name, level):
        chain = []
        cur = class_name
        seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            e = self.find(cur)
            if e is None:
                break
            aname, tfull = e
            chain.append((aname, tfull))
            base = self.asms[aname].types[tfull]['base']
            if not base or base.startswith('System.') or base in ('UnityEngine.MonoBehaviour', 'UnityEngine.ScriptableObject', 'UnityEngine.Object'):
                break
            cur = base
        # Unity 序列化顺序: 最深基类字段在前，派生类字段在后 —— 反转链
        chain.reverse()
        nodes = []
        for aname, tfull in chain:
            info = self.asms[aname].types[tfull]
            for fname, sig in info['fields']:
                try:
                    t = self.asms[aname].parse_field_sig(sig)
                except Exception:
                    continue
                n = self._node_for_type(t, fname, level)
                if n is not None:
                    nodes.append(n)
        return nodes

    def _is_unity_object_derived(self, ref):
        """判断类型是否 UnityEngine.Object 派生类（字段应为 PPtr）"""
        cur = ref
        seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            if cur in ('UnityEngine.Object', 'UnityEngine.MonoBehaviour', 'UnityEngine.ScriptableObject',
                       'UnityEngine.Component', 'UnityEngine.Behaviour'):
                return True
            entry = self.find(cur)
            if entry is None:
                return False
            cur = self.asms[entry[0]].types[entry[1]]['base']
            if cur and cur.startswith('System.'):
                return False
        return False

    def _node_for_type(self, t, fname, level):
        if t.kind == 'prim':
            return {'m_Level': level, 'm_Type': PRIM.get(t.et, 'map'), 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
        if t.kind == 'szarray':
            return self._vector(t.arr, fname, level)
        if t.kind == 'array':
            return self._vector(t.arr, fname, level)
        if t.kind in ('class', 'valuetype'):
            ref = t.ref
            if ref is None:
                return None
            if ref.startswith('UnityEngine.'):
                return self._unity_node(ref, fname, level)
            # enum 类型 -> int
            for a in self.asms.values():
                if ref in a.enum_types:
                    return {'m_Level': level, 'm_Type': 'int', 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0}
            # UnityEngine.Object 派生类（MonoBehaviour/ScriptableObject 等）→ PPtr 引用
            if self._is_unity_object_derived(ref):
                return self._pptr(fname, level)
            # [Serializable] 普通类/结构体（base 是 System.Object/ValueType 或找不到基类）→ 内联展开
            entry = self.find(ref)
            if entry is None:
                # 外部程序集类型未知，按 PPtr 兜底
                return self._pptr(fname, level)
            base = self.asms[entry[0]].types[entry[1]]['base']
            if base in (None, 'System.Object', 'System.ValueType', 'System.Enum') or ref in SERIALIZABLE_STRUCTS:
                children = self._class_fields(ref, level + 1)
                if children:
                    return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0, 'm_Children': children}
                return self._pptr(fname, level)
            # 其他（继承链复杂）→ PPtr
            return self._pptr(fname, level)
        if t.kind == 'genericinst':
            outer = t.gen[0]
            args = t.gen[1]
            if outer.ref in ('System.Collections.Generic.List`1',):
                return self._vector(args[0], fname, level)
            return None
        return None

    def _vector(self, elem_t, fname, level):
        elem_node = self._node_for_type(elem_t, 'data', level + 2)
        if elem_node is None:
            elem_node = {'m_Level': level + 2, 'm_Type': 'int', 'm_Name': 'data', 'm_ByteSize': 0, 'm_Version': 0}
        arr = {'m_Level': level + 1, 'm_Type': 'Array', 'm_Name': 'Array', 'm_ByteSize': 0, 'm_Version': 0,
               'm_Children': [
                   {'m_Level': level + 2, 'm_Type': 'int', 'm_Name': 'size', 'm_ByteSize': 0, 'm_Version': 0},
                   elem_node]}
        return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0, 'm_Children': [arr]}

    def _pptr(self, fname, level):
        return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                'm_Children': [
                    {'m_Level': level + 1, 'm_Type': 'int', 'm_Name': 'm_FileID', 'm_ByteSize': 0, 'm_Version': 0},
                    {'m_Level': level + 1, 'm_Type': 'SInt64', 'm_Name': 'm_PathID', 'm_ByteSize': 0, 'm_Version': 0}]}

    def _unity_node(self, ref, fname, level):
        if ref in ('UnityEngine.GameObject', 'UnityEngine.Sprite', 'UnityEngine.Texture2D',
                   'UnityEngine.AudioClip', 'UnityEngine.Material', 'UnityEngine.Object',
                   'UnityEngine.AudioSource', 'UnityEngine.Transform', 'UnityEngine.Font',
                   'UnityEngine.RuntimeAnimatorController', 'UnityEngine.Texture',
                   'UnityEngine.Animator', 'UnityEngine.Collider', 'UnityEngine.Collider2D',
                   'UnityEngine.Rigidbody', 'UnityEngine.Rigidbody2D'):
            return self._pptr(fname, level)
        if ref == 'UnityEngine.Vector2':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0}]}
        if ref == 'UnityEngine.Vector3':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'z', 'm_ByteSize': 0, 'm_Version': 0}]}
        if ref == 'UnityEngine.Vector4' or ref == 'UnityEngine.Quaternion':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'z', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'w', 'm_ByteSize': 0, 'm_Version': 0}]}
        if ref == 'UnityEngine.Color':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'r', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'g', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'b', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'a', 'm_ByteSize': 0, 'm_Version': 0}]}
        if ref == 'UnityEngine.Rect':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'x', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'y', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'width', 'm_ByteSize': 0, 'm_Version': 0},
                        {'m_Level': level+1, 'm_Type': 'float', 'm_Name': 'height', 'm_ByteSize': 0, 'm_Version': 0}]}
        if ref == 'UnityEngine.Matrix4x4':
            return {'m_Level': level, 'm_Type': fname, 'm_Name': fname, 'm_ByteSize': 0, 'm_Version': 0,
                    'm_Children': [{'m_Level': level+1, 'm_Type': 'float', 'm_Name': f'e{i:02d}', 'm_ByteSize': 0, 'm_Version': 0} for i in range(16)]}
        return self._pptr(fname, level)

# Fungus/游戏里以值方式内联序列化的结构
SERIALIZABLE_STRUCTS = {
    'Fungus.Variable', 'Fungus.Block', 'Fungus.Command',
    'Fungus.AnyVariableAndDataPair', 'Fungus.AnyVariableData',
    'Fungus.ConditionExpression', 'IfStruct', 'PosInIf',
    'Fungus.AnimatorData', 'Fungus.AudioSourceData', 'Fungus.BooleanData',
    'Fungus.CollectionData', 'Fungus.Collider2DData', 'Fungus.ColliderData',
    'Fungus.ColorData', 'Fungus.FloatData', 'Fungus.GameObjectData',
    'Fungus.IntegerData', 'Fungus.MaterialData', 'Fungus.Matrix4x4Data',
    'Fungus.ObjectData', 'Fungus.QuaternionData', 'Fungus.Rigidbody2DData',
    'Fungus.RigidbodyData', 'Fungus.SpriteData', 'Fungus.StringData',
    'Fungus.TextureData', 'Fungus.TransformData', 'Fungus.Vector2Data',
    'Fungus.Vector3Data', 'Fungus.Vector4Data',
    'CustomCommand.Base.ChoiceBase', 'CustomCommand.AliyaCommand',
    'CustomCommand.If', 'CustomCommand.Else', 'CustomCommand.EndIf',
    'CustomCommand.PlayerChoice', 'CustomCommand.AliyaMessage',
    'CustomCommand.PlayerInput', 'CustomCommand.DefaultChoice',
    'CustomCommand.InvisibleChoice', 'CustomCommand.WaitCondition',
    'CustomCommand.SetVariable', 'CustomCommand.CallBlock',
    'CustomCommand.CallFlowchart', 'CustomCommand.CallDailyPart',
    'CustomCommand.EndMark', 'CustomCommand.GetAchievement',
    'CustomCommand.ConfigPlayerSkip', 'CustomCommand.ConfigSpecialEnd',
    'CustomCommand.AliyaCommand', 'CustomCommand.DynamicWaitTime',
    'Fungus.Command', 'Fungus.Menu', 'Fungus.Say',
    'Fungus.VariableCondition', 'Fungus.Condition',
    'CustomCommand.SetEHValue', 'CustomCommand.SetENGRes',
    'CustomCommand.SetHeartRate', 'CustomCommand.SetO2ConsumeFactor',
    'CustomCommand.SetRadioValue',
    'CustomCommand.ActivateEH', 'CustomCommand.ActivateEOG', 'CustomCommand.ActivateRadio',
    'CustomCommand.BanEHControl', 'CustomCommand.BanEOGControl', 'CustomCommand.BanRadioControl',
    'CustomCommand.ChangeBGMusic', 'CustomCommand.ChangeRadioMusic',
    'CustomCommand.EnableRadioMusic', 'CustomCommand.DisableRadioMusic',
    'CustomCommand.ClampO2Res', 'CustomCommand.ClampWaterRes',
    'CustomCommand.HighlightButton', 'CustomCommand.RestartGame',
    'CustomCommand.ExitDailyInsert',
}

if __name__ == '__main__':
    asms = {}
    for k, v in DLLS.items():
        a = Assembly(v)
        asms[k] = a
        print(k, 'types:', len(a.types), 'enums:', len(a.enum_types))
    lay = Layouter(asms)
    # 验证几个关键类
    for cn in ['CustomCommand.If', 'Fungus.Flowchart', 'Fungus.Block', 'CustomCommand.PlayerChoice', 'CustomCommand.AliyaMessage']:
        entry = lay.find(cn)
        print(cn, '->', entry)
    # 保存布局
    os.makedirs(OUTDIR, exist_ok=True)
    print('OK')
