import csv, re
rows=[r for r in csv.DictReader(open('/workspace/nhl-sog/majority/graded_sides.csv')) if r['date']=='20261222' and int(float(r['agrees_n']))>=5]
text=open('/workspace/nhl-sog/majority/room_20261222.txt').read()
miss=0
for r in rows:
    sog=str(int(float(r['actual'])))
    price=float(r['price'])
    p=f"+{int(price)}" if price>0 else str(int(price))
    needle=f"{r['player']} ("
    line=None
    for ln in text.splitlines():
        if ln.startswith('- '+r['player']+' ('):
            line=ln
            break
    ok = line is not None and f"{r['side']} {r['line']}" in line and f"{r['agrees_n']}/7" in line and f"{r['result']} ({sog} SOG)" in line and f"at {p} DK" in line
    band = 'inside band' if str(r['in_band']).lower()=='true' else 'outside band'
    ok = ok and band in (line or '')
    if not ok:
        miss += 1
        print('MISMATCH', r['player'], r['side'], r['line'], r['result'], sog, p, r['in_band'], r['flags'], r['clean'])
        print('  LINE', line)
print('checked', len(rows), 'mismatches', miss)
