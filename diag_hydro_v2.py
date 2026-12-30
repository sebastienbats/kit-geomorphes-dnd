import json, gzip, glob, sys
wid = sys.argv[1] if len(sys.argv) > 1 else '96bbc5a97c'
p = glob.glob(f'data/worlds/{wid}/continents/0/grid_tactique.json*')[0]
op = gzip.open if p.endswith('.gz') else open
g = json.load(op(p,'rt',encoding='utf-8'))
rows = g['grid'] if isinstance(g,dict) and 'grid' in g else g
H, W = len(rows), len(rows[0])

def fam(x,y):
    if 0<=x<W and 0<=y<H:
        c=rows[y][x]
        if isinstance(c,(list,tuple)) and len(c)>=3 and isinstance(c[2],list):
            cnt={}
            for e in c[2]:
                if isinstance(e,(list,tuple)) and isinstance(e[0],str):
                    cnt[e[0]]=cnt.get(e[0],0)+1
            return max(cnt,key=cnt.get) if cnt else None
    return None

# Layouts à tester : pointy-top ET flat-top
NEIGH = {
 'oddR_right': {   # pointy-top, lignes impaires décalées à DROITE
   'even': [(1,0),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1)],
   'odd' : [(1,0),(1,1),(0,1),(-1,0),(0,-1),(1,-1)]},
 'evenR_right': {  # pointy-top, lignes paires décalées à DROITE
   'even': [(1,0),(1,1),(0,1),(-1,0),(0,-1),(1,-1)],
   'odd' : [(1,0),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1)]},
 'oddQ_right': {   # flat-top, colonnes impaires décalées en BAS
   'even': [(0,-1),(1,-1),(1,0),(0,1),(-1,0),(-1,-1)],
   'odd' : [(0,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0)]},
 'evenQ_right': {  # flat-top, colonnes paires décalées en BAS
   'even': [(0,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0)],
   'odd' : [(0,-1),(1,-1),(1,0),(0,1),(-1,0),(-1,-1)]},
}

def nbr(layout,x,y,slot):
    t = NEIGH[layout]['even'] if (y%2==0 if 'R' in layout else x%2==0) else NEIGH[layout]['odd']
    dx,dy = t[slot]; return x+dx,y+dy

DIRS=list(range(6))
best=None
for layout in NEIGH:
  for rev in (False,True):
    base=[0,5,4,3,2,1] if rev else DIRS
    for r in range(6):
      perm=[base[(i+r)%6] for i in DIRS]
      score=tot=0
      for y in range(H):
        for x in range(W):
          c=rows[y][x]
          edges=c[2] if isinstance(c,(list,tuple)) and len(c)>=3 else []
          for i in range(6):
            if i<len(edges) and isinstance(edges[i],(list,tuple)) and isinstance(edges[i][0],str):
              nx,ny=nbr(layout,x,y,perm[i]); nb=fam(nx,ny)
              if nb is None: continue
              tot+=1
              if edges[i][0]==nb: score+=1
      acc=score/max(tot,1)
      if best is None or acc>best['acc']:
        best={'acc':acc,'layout':layout,'rev':rev,'rot':r,'perm':perm,'score':score,'tot':tot}

print(f"=== MEILLEURE TABLE ===")
print(f"layout={best['layout']}  sens={'anti-horaire' if best['rev'] else 'horaire'}  rotation={best['rot']}")
print(f"précision = {best['acc']*100:.1f}%  ({best['score']}/{best['tot']})")
print(f"PERM (edge i -> slot) = {best['perm']}")
