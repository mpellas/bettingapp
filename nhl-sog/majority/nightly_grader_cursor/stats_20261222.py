import csv
from collections import defaultdict, Counter

rows=list(csv.DictReader(open('/workspace/nhl-sog/majority/graded_sides.csv')))

def agrees(r):
    return int(float(r['agrees_n']))

def decided(r):
    return r['result'] in ('W','L')

def void(r):
    return r['result'] not in ('W','L','') and r['result'].lower() not in ('pending',)

def inband(r):
    return str(r['in_band']).lower() in ('true','1','yes')

def summ(rs, label):
    w=sum(1 for r in rs if r['result']=='W')
    l=sum(1 for r in rs if r['result']=='L')
    v=sum(1 for r in rs if r['result'] not in ('W','L','') and 'pend' not in r['result'].lower())
    pend=sum(1 for r in rs if 'pend' in r['result'].lower() or r['result']=='')
    priced=[r for r in rs if r['result'] in ('W','L') and r['units'] not in ('',None)]
    units=sum(float(r['units']) for r in priced)
    # break-even implied: average of implied prob from american price
    imps=[]
    for r in priced:
        p=float(r['price'])
        if p<0:
            imps.append((-p)/((-p)+100))
        else:
            imps.append(100/(p+100))
    be=100*sum(imps)/len(imps) if imps else None
    hit=100*w/(w+l) if w+l else None
    print(f"{label}: {w}-{l}-{v} void, pending {pend}, hit {hit:.1f}% of {w+l} vs BE {be:.1f}%, {units:+.2f}u on {len(priced)}" if hit is not None else f"{label}: empty")

five=[r for r in rows if agrees(r)>=5]
print('results values', Counter(r['result'] for r in rows))
summ(five, 'cum 5+')
summ([r for r in five if inband(r)], 'cum 5+ inside')
summ([r for r in five if not inband(r)], 'cum 5+ outside')
ex5=[r for r in rows if agrees(r)==5]
summ(ex5, 'exact 5')
summ([r for r in ex5 if inband(r)], 'exact 5 inside')
summ([r for r in ex5 if not inband(r)], 'exact 5 outside')

tonight=[r for r in five if r['date']=='20261222']
summ(tonight, 'tonight 5+')
print('tonight books', Counter(r['price_source'] for r in tonight))
print('tonight inband', Counter(r['in_band'] for r in tonight))

# teams from D files
import glob
teams={}
for p in glob.glob('/workspace/nhl-sog/picks/20261222_D*.csv'):
    try:
        d=list(csv.DictReader(open(p)))
    except Exception as e:
        print('skip', p, e)
        continue
    cols=d[0].keys() if d else []
print('D cols sample done')
print(open('/workspace/nhl-sog/picks/20261222_D.csv').readline().strip())

# look for team column
for p in ['/workspace/nhl-sog/picks/20261222_D_1238.csv','/workspace/nhl-sog/sheets/20261222_D_1238_picks.xlsx']:
    print('exists?', p)
