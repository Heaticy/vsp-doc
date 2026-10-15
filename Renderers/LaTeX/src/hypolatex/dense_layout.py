"""Deterministic measured rectangle packing; no content deletion or font shrinking.

The 12-column lattice gives adjacent groups common alignment lines. A bounded
beam enumerates row partitions; column/mosaic families provide alternate cuts.
Measurements are supplied by the actual output renderer, not a character count.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import combinations
from functools import lru_cache
import math


class DenseLayoutError(ValueError):
    pass


@dataclass(frozen=True)
class Placement:
    index: int
    x: float
    y: float
    width: float
    height: float
    flow: str


def compositions(total: int, count: int, minimum: int = 2):
    if count == 1:
        if total >= minimum:
            yield (total,)
        return
    for first in range(minimum, total - minimum * (count - 1) + 1):
        for rest in compositions(total - first, count - 1, minimum):
            yield (first, *rest)


def solve(panels: list[dict], width: float, height: float, gap: float,
          layout: str = "auto", seed: int = 0) -> dict:
    if not panels or len(panels) > 24 or width <= gap * 6 or height <= 0:
        raise DenseLayoutError("dense requires 1..24 panels and a positive usable area")
    if layout not in {"auto", "rows", "columns", "mosaic"}:
        raise DenseLayoutError("unknown dense layout")
    if not all(math.isfinite(v) for v in (width, height, gap)) or gap < 0:
        raise DenseLayoutError("dense dimensions must be finite")
    unit = (width + gap) / 12
    text_areas=[min(((unit*int(col)-gap)*h for col,values in panel['sizes'].items() for h in values.values() if math.isfinite(h) and h>0),default=0) for panel in panels]
    def best(index, col):
        values = panels[index]["sizes"].get(str(col), {})
        viable = [(h, flow) for flow, h in values.items() if math.isfinite(h) and h > 0]
        return min(viable) if viable else (math.inf, "stack")
    def occupied(items):
        return sum(panels[p.index].get('areas',{}).get(str(round((p.width+gap)/unit)),{}).get(p.flow,p.width*p.height) if panels[p.index].get('kind')=='visual' else min(p.width*p.height,text_areas[p.index]*1.1) for p in items)
    def rank(items, used_height):
        area=occupied(items)
        # Count both unused space and uneven gaps inside rows. Keep text and
        # image panels on equal footing; weight affects desired area share.
        void=width*used_height-area
        imbalance=0.0
        for p in items:
            weight=panels[p.index].get('weight',1)
            if panels[p.index].get('kind')=='visual':
                imbalance+=max(0, area/len(items)*weight*.22-p.width*p.height)
        alignment=sum(p.width*p.width/max(.25,panels[p.index].get('weight',1)) for p in items)
        return area-.65*void-2*imbalance-.02*alignment
    @lru_cache(maxsize=2048)
    def rows(indices, columns=12):
        states=[(0.0, [], 0)]
        done=[]
        # Beam is indexed by consumed count; earlier states cannot starve the
        # later ones solely by containing fewer panels.
        buckets={0:states}
        for pos in range(len(indices)):
            options=buckets.get(pos,[])
            options=sorted(options,key=lambda s:(-rank(s[1],s[0]),s[0]))[:24]
            for used,placed,_ in options:
                for count in range(1,min(4,len(indices)-pos)+1):
                    for widths in compositions(columns,count):
                        hs=[best(indices[pos+j],col) for j,col in enumerate(widths)]
                        rowh=max(h for h,_ in hs)
                        y=used+(gap if placed else 0)
                        if y+rowh>height+1e-6: continue
                        x=0;new=[]
                        for j,(col,(h,flow)) in enumerate(zip(widths,hs)):
                            w=unit*col-gap
                            new.append(Placement(indices[pos+j],x,y,w,h,flow));x+=w+gap
                        state=(y+rowh,placed+new,pos+count)
                        if pos+count==len(indices):done.append(state)
                        else:buckets.setdefault(pos+count,[]).append(state)
            # Avoid unbounded intermediate lists for many small panels.
            for k in list(buckets):
                if k>pos and len(buckets[k])>400:
                    buckets[k]=sorted(buckets[k],key=lambda s:(-rank(s[1],s[0]),s[0]))[:80]
        return sorted(done,key=lambda s:(-rank(s[1],s[0]),s[0]))[:4]
    candidates=[]
    ids=tuple(range(len(panels)))
    if layout in {"auto","rows"}:
        candidates.extend((rank(p,h),'rows',p,h) for h,p,_ in rows(ids))
    if layout in {"auto","columns","mosaic"}:
        for count in range(1,min(3,len(ids))+1):
            for cuts in combinations(range(1,len(ids)),count-1):
                if len(ids)>12 and any(abs(c-len(ids)*(j+1)/count)>2 for j,c in enumerate(cuts)):continue
                groups=[ids[a:b] for a,b in zip((0,*cuts),(*cuts,len(ids)))]
                for widths in compositions(12,count,3):
                    x=0;placed=[];maxh=0;valid=True
                    for group,col in zip(groups,widths):
                        if layout=='mosaic':
                            options=rows(group,col)
                            if not options:valid=False;break
                            h,part,_=options[0]
                        else:
                            h=0;part=[]
                            for idx in group:
                                ph,flow=best(idx,col)
                                if part:h+=gap
                                part.append(Placement(idx,0,h,unit*col-gap,ph,flow));h+=ph
                            if h>height+1e-6:valid=False;break
                        placed.extend(Placement(p.index,p.x+x,p.y,p.width,p.height,p.flow) for p in part)
                        maxh=max(maxh,h);x+=unit*col
                    if valid:candidates.append((rank(placed,maxh),'mosaic' if layout=='mosaic' else 'columns',placed,maxh))
    if layout=='auto':
        try:
            mixed=solve(panels,width,height,gap,'mosaic',0)
            candidates.append((mixed['score'],mixed['family'],[Placement(**p) for p in mixed['placements']],mixed['height']))
        except DenseLayoutError:pass
    if not candidates:
        raise DenseLayoutError("No dense layout fits all panels. Shorten descriptions, choose a smaller fontsize, or move a panel; no content was removed.")
    candidates.sort(key=lambda c:(-c[0],c[1],c[3]))
    # Seeds only choose among similarly good candidates, preserving quality.
    close=[c for c in candidates if c[0]>=candidates[0][0]-abs(candidates[0][0])*.06][:8]
    score,family,placements,used=close[seed%len(close)]
    return {'family':family,'score':score,'height':used,'placements':[p.__dict__ for p in placements]}


def grow(plan: dict, layers: list[list[dict]], level: int, width: float, height: float, gap: float) -> dict:
    """Spend remaining vertical space on individual images, preserving cut order."""
    base=sorted([dict(p,level=level) for p in plan['placements']],key=lambda p:(p['y'],p['x']))
    positions=[dict(p) for p in base];unit=(width+gap)/12
    def area(p,lev,flow=None):
        return layers[lev][p['index']].get('areas',{}).get(str(round((p['width']+gap)/unit)),{}).get(flow or p['flow'],0)
    for _ in range(168):
        choices=[]
        for i,p in enumerate(positions):
            if layers[0][p['index']].get('kind')!='visual':continue
            col=str(round((p['width']+gap)/unit))
            for lev in range(p['level']+1):
                for flow,h in layers[lev][p['index']]['sizes'].get(col,{}).items():
                    if not math.isfinite(h):continue
                    gain=area(p,lev,flow)-area(p,p['level'])
                    if gain<.01:continue
                    trial=[dict(q) for q in positions];trial[i].update(height=h,level=lev,flow=flow)
                    for j,q in enumerate(trial):
                        q['y']=max([base[j]['y']]+[a['y']+a['height']+gap for a in trial[:j] if min(a['x']+a['width'],q['x']+q['width'])>max(a['x'],q['x'])+.001])
                    if max(q['y']+q['height'] for q in trial)>height+.001:continue
                    choices.append((gain/(max(0,h-p['height'])+1),-i,trial))
        if not choices:break
        positions=max(choices,key=lambda c:(c[0],c[1]))[2]
    return dict(plan,placements=positions,height=max(p['y']+p['height'] for p in positions))


def topic_regions(count, width, height, gap, columns=0, weights=''):
    """Stable outer grid; independent of inner optimization and random seed."""
    if not isinstance(count,int) or not 1<=count<=8:
        raise DenseLayoutError('Dense topics must number 1..8')
    if int(columns)!=columns or not 0<=columns<=4:
        raise DenseLayoutError('columns must be 1..4, or omitted')
    cols=int(columns) or (count if count<=3 else 2 if count==4 else 3)
    rows=math.ceil(count/cols)
    try:ws=[float(w) for w in weights.split(',')] if weights else [1.0]*cols
    except ValueError as e:raise DenseLayoutError('invalid column-weights') from e
    if len(ws)!=cols or any(not math.isfinite(w) or not 0<w<=10 for w in ws):
        raise DenseLayoutError('column-weights must provide one positive weight per column (max 10)')
    usable=width-gap*(cols-1);rh=(height-gap*(rows-1))/rows
    if usable<=0 or rh<=0:raise DenseLayoutError('Topic regions have no usable area')
    widths=[usable*w/sum(ws) for w in ws]
    return [dict(index=i,x=sum(widths[:i%cols])+gap*(i%cols),y=(i//cols)*(rh+gap),width=widths[i%cols],height=rh) for i in range(count)]
