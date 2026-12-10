"""Minimal S-expression parser/writer for KiCad files, keeping atoms verbatim."""
import re

TOK = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)', re.S)


def parse(text):
    stack = [[]]
    for m in TOK.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop(); stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0][0]


def unq(a):
    return a[1:-1].replace('\\"', '"').replace('\\\\', '\\') if isinstance(a, str) and a.startswith('"') else a


def q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def dump(n, ind=0):
    if not isinstance(n, list):
        return n
    simple = all(not isinstance(c, list) for c in n)
    if simple:
        return '(' + ' '.join(n) + ')'
    out = '(' + ' '.join(c for c in n if not isinstance(c, list) and n.index(c) == 0 or False)
    parts = []
    head = []
    i = 0
    while i < len(n) and not isinstance(n[i], list):
        head.append(n[i]); i += 1
    s = '(' + ' '.join(head)
    for c in n[i:]:
        if isinstance(c, list):
            s += '\n' + '\t' * (ind + 1) + dump(c, ind + 1)
        else:
            s += ' ' + c
    return s + '\n' + '\t' * ind + ')'


def find(n, key):
    return [c for c in n if isinstance(c, list) and c and c[0] == key]


def get(n, key):
    r = find(n, key)
    return r[0] if r else None


def prop(sym, name):
    for p in find(sym, 'property'):
        if unq(p[1]) == name:
            return p
    return None
