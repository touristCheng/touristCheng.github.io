"""Parse awesome-cv \\cventry publication blocks into JSON for the website."""
import json, re, sys

def blocks(tex):
    tex = '\n'.join(l for l in tex.split('\n') if not l.lstrip().startswith('%'))
    starts = [m.start() for m in re.finditer(r'\\cventry', tex)]
    end = tex.index('\\end{cventries}')
    b = starts + [end]
    return [tex[x:y] for x, y in zip(b, b[1:])]

def balanced(s, i):
    """s[i] == '{' -> return (content, index after closing brace)."""
    assert s[i] == '{', s[i:i+30]
    depth = 0
    for j in range(i, len(s)):
        if s[j] == '{': depth += 1
        elif s[j] == '}':
            depth -= 1
            if depth == 0:
                return s[i+1:j], j+1
    raise ValueError('unbalanced')

def args(s, n):
    out, i = [], s.index('\\cventry') + len('\\cventry')
    while len(out) < n:
        while s[i] != '{':
            if s[i] == '%':
                i = s.index('\n', i)
            i += 1
        a, i = balanced(s, i)
        out.append(a)
    return out

def items(desc):
    res, i = [], 0
    while True:
        k = desc.find('\\item', i)
        if k < 0: break
        j = k + 5
        while desc[j] in ' \t\n': j += 1
        c, i = balanced(desc, j)
        res.append(c)
    return res

def clean(t):
    t = re.sub(r'\s+', ' ', t).strip()
    t = t.replace('\\\\', ' ').replace('\\newline', ' ')
    t = re.sub(r'\$\^\{?\\textdagger\}?\$', '†', t)
    t = re.sub(r'\$\^\{?\*\}?\$', '*', t)
    t = t.replace('DR$^2$', 'DR²').replace('\\%', '%').replace('\\&', '&')
    t = re.sub(r'\\mbox\{([^}]*)\}', r'\1', t)
    t = re.sub(r'\\underline\{([^}]*)\}', r'<b>\1</b>', t)
    t = re.sub(r'\{(Shuo Cheng)\}', r'\1', t)
    # bold any plain "Shuo Cheng" not already bold
    t = re.sub(r'(?<!<b>)Shuo Cheng(?!</b>|\*</b>)', r'<b>Shuo Cheng</b>', t)
    t = re.sub(r'<b>Shuo Cheng</b>\*', '<b>Shuo Cheng*</b>', t)
    t = t.replace('<b>Shuo Cheng*</b>', '<b>Shuo Cheng</b>*')
    t = re.sub(r'\s+,', ',', t)
    return t.strip(' {}')

def split_award(t):
    m = re.search(r'\\textcolor\{myred\}\{\((.*)\)\}', t)
    if not m: return clean(t), None
    return clean(t[:m.start()]), clean(m.group(1))

def parse(tex):
    out = []
    for b in blocks(tex):
        pos, title, _, _, desc = args(b, 5)
        lm = re.search(r'\\pubitem\{([^}]*)\}\{', title)
        label = lm.group(1).replace('pub:', '')
        ttl, _ = balanced(title, lm.end() - 1)
        links = [(lab, url) for url, lab in re.findall(r'\\href\{([^}]*)\}\{\[\\textcolor\{blue\}\{(\w+)\}\]\}', pos) if url]
        its = items(desc)
        authors = clean(its[0])
        venues = [split_award(x) for x in its[1:]]
        out.append(dict(id=label, title=clean(ttl), links=links, authors=authors, venues=venues))
    return out

if __name__ == '__main__':
    main = parse(open(sys.argv[1]).read())
    sel = [p['id'] for p in parse(open(sys.argv[2]).read())]
    json.dump(dict(all=main, selected=sel), open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
    for p in main:
        print(('*' if p['id'] in sel else ' '), p['id'], '|', p['title'][:50], '|', p['venues'][0], '|', [l for l, _ in p['links']])
    print(p['authors'] if False else main[0]['authors'])
    print(main[4]['authors'])
