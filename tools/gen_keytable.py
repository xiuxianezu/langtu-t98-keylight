"""tools/gen_keytable.py —— 由 layout.json 生成 KeyLightCross/KeyTable.g.cs

在 tools 目录里执行：python gen_keytable.py
名称重复的键（主键区数字与小键盘数字同名）第二个起加 _np 后缀。
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
layout = json.load(open(os.path.join(HERE, 'layout.json'), encoding='utf-8'))
OUT = os.path.join(HERE, '..', 'cross', 'KeyLightCross', 'KeyTable.g.cs')


def cs(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


rows, seen = [], {}
for k in layout:
    n = k['name']
    seen[n] = seen.get(n, 0) + 1
    if seen[n] > 1:
        n = n + '_np'
    rows.append((n, int(k.get('idx') or 0)))
rows.sort(key=lambda r: r[1])

L = ['namespace KeyLightCross', '{',
     '    // 自动生成：tools/gen_keytable.py ← tools/layout.json，不要手改',
     '    public static class KeyTable', '    {',
     '        public static readonly (string Name, int Idx)[] All =',
     '        {']
L += ['            (%s, %d),' % (cs(n), i) for n, i in rows]
L += ['        };',
      '',
      '        public static bool TryIdx(string name, out int idx)',
      '        {',
      '            foreach (var e in All)',
      '                if (string.Equals(e.Name, name, System.StringComparison.OrdinalIgnoreCase))',
      '                { idx = e.Idx; return true; }',
      '            idx = 0;',
      '            return false;',
      '        }',
      '',
      '        public static string NameOf(int idx)',
      '        {',
      '            foreach (var e in All)',
      '                if (e.Idx == idx) return e.Name;',
      '            return idx.ToString();',
      '        }',
      '    }', '}', '']

with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(L))
print('keytable generated, keys=%d -> %s' % (len(rows), os.path.normpath(OUT)))
