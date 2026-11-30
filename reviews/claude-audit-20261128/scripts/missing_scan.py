import ast, os, re, sys, subprocess, importlib.util
root = sys.argv[1]
files = subprocess.run(['git','-C',root,'ls-files'],capture_output=True,text=True).stdout.split('\n')
files = [f for f in files if f and not f.startswith('reviews/') and '.bak' not in f]
py = [f for f in files if f.endswith('.py')]
sh = [f for f in files if f.endswith('.sh')]
allpaths = set(files)
basenames = {}
for f in files: basenames.setdefault(os.path.basename(f), []).append(f)
stdlib = set(sys.stdlib_module_names)
missing_imports = {}
for f in py:
    try: tree = ast.parse(open(os.path.join(root,f), encoding='utf-8', errors='ignore').read())
    except Exception: continue
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import): mods |= {a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0: mods.add(n.module.split('.')[0])
    for mname in mods:
        if mname in stdlib: continue
        if importlib.util.find_spec(mname) is not None: continue
        if mname + '.py' in basenames or any(p.split('/')[-2:-1] == [mname] for p in files if p.endswith('__init__.py')) or any(f'/{mname}/' in '/'+p for p in files): continue
        missing_imports.setdefault(mname, []).append(f)
print('== local imports with no matching file in repo (and not installed):')
for k, v in sorted(missing_imports.items()): print(f'  {k}: imported by {v[:4]}')
ref = re.compile(r'([A-Za-z0-9_./$-]+\.(?:py|sh))\b')
missing_refs = {}
for f in py + sh:
    txt = open(os.path.join(root,f), encoding='utf-8', errors='ignore').read()
    for m in ref.findall(txt):
        b = os.path.basename(m)
        if b in basenames or '$' in m or '*' in m or b.startswith('.') or b in ('setup.py',): continue
        missing_refs.setdefault(b, set()).add(f)
print('== script names referenced in code but not present anywhere in repo:')
for k, v in sorted(missing_refs.items()): print(f'  {k}: referenced by {sorted(v)[:4]}')
