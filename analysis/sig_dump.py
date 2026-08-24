import sys, os
sys.path.insert(0, r"C:/Users/huangshaozheng/WorkBuddy/2026-08-23-19-57-29/analysis")
from build_typetree2 import Assembly, DLLS

asms = {}
for k, v in DLLS.items():
    asms[k] = Assembly(v)

# 打印关键类的完整字段签名
for asm_name in ['csharp', 'fungus']:
    a = asms[asm_name]
    for tn in ['Block', 'Command', 'PlayerChoice', 'AliyaMessage', 'If', 'WaitTime', 'CallBlock']:
        full = ('CustomCommand.' + tn) if asm_name == 'csharp' and tn in ('PlayerChoice','AliyaMessage','If','WaitTime','CallBlock') else tn
        if asm_name == 'fungus':
            full = 'Fungus.' + tn
        if full in a.types:
            info = a.types[full]
            print(f"\n=== {full} (base={info['base']}) ===")
            for fname, sig in info['fields']:
                t = a.parse_field_sig(sig)
                print(f"  {fname}: {t!r} sig={sig.hex()}")
