"""Content-aware outer topic search. Topic membership remains a hard constraint."""
from __future__ import annotations
import math
from hypolatex.dense_layout import DenseLayoutError


def candidates(count, width, height, gap, order='auto', after=None):
    if not isinstance(count,int) or not 1<=count<=8 or not all(math.isfinite(v) for v in (width,height,gap)) or min(width,height)<=0 or gap<0:
        raise DenseLayoutError('Outer layout requires 1..8 topics and a positive canvas')
    if order not in ('auto','source'):raise DenseLayoutError('topic-order must be auto or source')
    after=after or [[] for _ in range(count)]
    if len(after)!=count or any(not isinstance(j,int) or not 0<=j<count for refs in after for j in refs):raise DenseLayoutError('Invalid topic dependency index')
    # Stable topological order. An explicit dependency takes precedence over the
    # source position; absent dependencies, the leading topic stays first.
    remaining=list(range(count));topological=[]
    while remaining:
        ready=next((i for i in remaining if all(j in topological for j in after[i])),None)
        if ready is None:raise DenseLayoutError('Topic dependencies contain a cycle')
        remaining.remove(ready);topological.append(ready)
    def valid(seq):return all(seq.index(j)<seq.index(i) for i in range(count) for j in after[i])
    if order=='source' and not valid(list(range(count))):raise DenseLayoutError('Source topic order conflicts with after dependencies')
    base=list(range(count)) if order=='source' else topological
    orders=[base]
    if order=='auto':
        for topic in base[1:]:
            seq=[i for i in base if i!=topic]+[topic]
            if valid(seq) and seq not in orders:orders.append(seq)
    result=[];seen=set()
    def add(rects,family,seq):
        key=tuple((r['index'],round(r['x'],5),round(r['y'],5),round(r['width'],5),round(r['height'],5)) for r in rects)
        if key not in seen:seen.add(key);result.append(dict(regions=rects,family=family,order=seq))
    def proportions(n):
        return [[1]] if n==1 else [[1,1],[1,2],[2,1],[2,3],[3,2]] if n==2 else [[1,1,1],[1,2,2],[2,1,2],[2,2,1]] if n==3 else [[1,1,1,1]]
    if count==1:return [dict(regions=[dict(index=0,x=0,y=0,width=width,height=height)],family='single',order=[0])]
    for seq in orders:
        if count<=4 and seq==base:
            for ws in proportions(count):
                x=0;rects=[]
                for i,w in zip(seq,ws):
                    rw=(width-gap*(count-1))*w/sum(ws);rects.append(dict(index=i,x=x,y=0,width=rw,height=height));x+=rw+gap
                add(rects,f'row-{count}',seq)
        for first in range(max(1,count-4),min(4,count-1)+1):
            second=count-first
            # Moving a peer is only allowed to make it a final spanning topic.
            if seq!=base and second!=1:continue
            for fraction in [.25,.35,.45,.5,.55,.65,.75]:
                h1=(height-gap)*fraction;h2=height-gap-h1
                for a in proportions(first):
                    for b in proportions(second):
                        rects=[]
                        for ids,ws,y,h in [(seq[:first],a,0,h1),(seq[first:],b,h1+gap,h2)]:
                            x=0
                            for i,w in zip(ids,ws):
                                rw=(width-gap*(len(ids)-1))*w/sum(ws);rects.append(dict(index=i,x=x,y=y,width=rw,height=h));x+=rw+gap
                        add(rects,f'rows-{first}-{second}',seq)
    # A tall leading topic beside its peers is another useful, ordered cut.
    if count>=3:
        for a in range(1,min(4,count-2)+1):
            for b in range(1,min(4,count-a-1)+1):
                c=count-a-b
                if not 1<=c<=4:continue
                for hs in [[1,1,1],[1,2,1],[2,1,1],[1,1,2]]:
                    rects=[];offset=0;y=0
                    for n,hh in zip([a,b,c],hs):
                        h=(height-2*gap)*hh/sum(hs);w=(width-gap*(n-1))/n
                        rects.extend(dict(index=base[offset+j],x=j*(w+gap),y=y,width=w,height=h) for j in range(n))
                        y+=h+gap;offset+=n
                    add(rects,f'rows-{a}-{b}-{c}',base)
    for hs in [[1]*count]+[[2 if i==j else 1 for i in range(count)] for j in range(count)]:
        y=0;rects=[]
        for i,hh in zip(base,hs):
            h=(height-gap*(count-1))*hh/sum(hs);rects.append(dict(index=i,x=0,y=y,width=width,height=h));y+=h+gap
        add(rects,'stacked-topics',base)
    if count>=3:
        for fraction in [.33,.4,.5,.6,.67]:
            w=(width-gap)*fraction;rh=(height-gap*(count-2))/(count-1)
            rects=[dict(index=base[0],x=0,y=0,width=w,height=height)]
            rects += [dict(index=i,x=w+gap,y=j*(rh+gap),width=width-gap-w,height=rh) for j,i in enumerate(base[1:])]
            add(rects,'lead-column',base)
    # Recursive cut: a tall lead next to two peers and a spanning final topic.
    if count==4:
        for fraction in [.25,.33,.4]:
            left=(width-gap)*fraction;right=width-gap-left;x=left+gap
            for vertical in [.4,.5,.6]:
                top=(height-gap)*vertical;bottom=height-gap-top
                for ws in proportions(2):
                    a=(right-gap)*ws[0]/sum(ws);b=right-gap-a
                    add([dict(index=base[0],x=0,y=0,width=left,height=height),
                         dict(index=base[1],x=x,y=0,width=a,height=top),
                         dict(index=base[2],x=x+a+gap,y=0,width=b,height=top),
                         dict(index=base[3],x=x,y=top+gap,width=right,height=bottom)],'lead-with-split',base)
    return result


def score(candidate, results, width, height):
    # Fair utility prevents one large picture consuming the page. Waste and
    # landscape width demand are additional, geometry-derived objectives.
    utility=0;waste=0;width_loss=0
    for rect,info in zip(candidate['regions'],results):
        ink=max(1,info['ink']);utility+=math.log(ink)
        waste+=(1-min(1,ink/(rect['width']*rect['height'])))**2
        preferred=min(width,height*.42*max(1,info.get('aspect',1)))
        width_loss+=max(0,1-rect['width']/preferred)**2
    seq=candidate['order'];inversions=sum(a>b for i,a in enumerate(seq) for b in seq[i+1:])
    images=[im for info in results for im in info.get('images',[]) if im['area']>0]
    sizes=sorted(im['area'] for im in images);starvation=0
    if sizes:
        middle=(sizes[(len(sizes)-1)//2]+sizes[len(sizes)//2])/2
        starvation=sum(max(0,1-im['area']/(middle*.5))**2*im['weight'] for im in images)
    return utility-.35*waste-4.0*width_loss-.04*inversions-.8*starvation


def ink_area(plan, layers, width, gap):
    unit=(width+gap)/12;total=0
    for p in plan['placements']:
        panel=layers[p['level']][p['index']];col=str(round((p['width']+gap)/unit))
        if panel['kind']=='visual':total+=panel.get('areas',{}).get(col,{}).get(p['flow'],p['width']*p['height'])
        else:
            least=min(((unit*int(c)-gap)*h for c,flows in panel['sizes'].items() for h in flows.values()),default=0)
            total+=min(p['width']*p['height'],least*1.1)
    return total


def image_quality(plan,layers,width,gap):
    unit=(width+gap)/12;result=[]
    for p in plan['placements']:
        panel=layers[p['level']][p['index']];count=panel.get('imageCount',0)
        if count:
            area=panel.get('imageAreas',{}).get(str(round((p['width']+gap)/unit)),{}).get(p['flow'],0)/count
            result.extend(dict(area=area,weight=panel.get('weight',1)) for _ in range(count))
    return result
