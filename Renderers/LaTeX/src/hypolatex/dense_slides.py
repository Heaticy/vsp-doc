"""Measure panels and formula boxes with XeLaTeX; pack inside hard topic regions."""
from __future__ import annotations
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from hypolatex import resource_files
from hypolatex import topic_search
from hypolatex.dense_layout import DenseLayoutError, solve, grow, topic_regions

_MARKER=re.compile(r'^%HYPO-DENSE (.+)$',re.MULTILINE)
_PT_TO_MM=25.4/72.27

def _box(content: str, width: float, fontsize: float, image_height: float = 10000) -> str:
    return (rf'\begin{{minipage}}[t]{{{width:.5f}pt}}\vspace{{0pt}}'
            rf'\renewcommand{{\normalsize}}{{\fontsize{{{fontsize}}}{{{fontsize*1.22}}}\selectfont}}\normalsize'
            r'\let\small\normalsize\let\footnotesize\normalsize'
            rf'\def\HypoDenseImageHeight{{{image_height:.4f}pt}}'
            r'\setlength{\parindent}{0pt}\setlength{\parskip}{1pt}\raggedright'
            '\n'+content+'\n'+r'\end{minipage}')

def layout_tex(path: Path, source: Path) -> None:
    tex=path.read_text(encoding='utf-8');matches=list(_MARKER.finditer(tex))
    if not matches:return
    if not shutil.which('xelatex'):raise DenseLayoutError('dense slide conversion requires XeLaTeX for actual measurements')
    groups=[json.loads(m.group(1)) for m in matches]
    for group in groups:
        ids=[p['id'] for p in group['panels']]
        if len(ids)!=len(set(ids)):raise DenseLayoutError('dense panel ids must be unique within a page')
    resource_files.prepare_markdown_resources(source,path.parent)
    preamble=tex.split(r'\begin{document}',1)[0]
    def compile_probe(body):
        with tempfile.TemporaryDirectory(prefix='.dense-',dir=path.parent) as tmp:
            work=Path(tmp);probe=work/'measure.tex'
            probe.write_text(preamble+'\n'+r'\begin{document}\newsavebox{\DenseBox}\begin{frame}[fragile]'+'\n'+body+'\n'+r'\end{frame}'+'\n'+r'\end{document}',encoding='utf-8')
            from hypolatex.build import _latex_environment
            result=subprocess.run(['xelatex','-interaction=nonstopmode','-halt-on-error',f'-output-directory={work}',str(probe)],cwd=path.parent,env=_latex_environment(),capture_output=True,text=True,timeout=180)
            log=(work/'measure.log').read_text(errors='replace') if (work/'measure.log').exists() else result.stdout
            if result.returncode:raise DenseLayoutError('Dense panel measurement failed:\n'+log[-3500:])
            return log
    dimensions=compile_probe(r'\typeout{HD-AREA: \the\textwidth,\the\textheight}\null')
    match=re.search(r'HD-AREA: ([\d.]+)pt,([\d.]+)pt',dimensions)
    if not match:raise DenseLayoutError('Could not measure the slide content area')
    width,text_height=map(float,match.groups());height=text_height-54;padding=2.0
    contexts=[];roots=[];body=[]
    for gi,group in enumerate(groups):
        cfg=group['config'];gap=cfg['gap']/_PT_TO_MM;topics=group.get('topics') or []
        adaptive=bool(topics) and not cfg.get('columns') and not cfg.get('column_weights')
        if topics:
            ids=[t['id'] for t in topics]
            if len(ids)!=len(set(ids)):raise DenseLayoutError('Topic ids must be unique')
            dependencies=[]
            for t in topics:
                refs=[v.strip() for v in t.get('after','').split(',') if v.strip()]
                if any(ref not in ids for ref in refs):raise DenseLayoutError('Unknown topic in after dependency')
                dependencies.append([ids.index(ref) for ref in refs])
            choices=topic_search.candidates(len(topics),width,height,gap*1.5,cfg.get('topic_order','auto'),dependencies) if adaptive else [dict(regions=topic_regions(len(topics),width,height,gap*1.5,cfg.get('columns',0),cfg.get('column_weights','')),family='fixed-grid',order=list(range(len(topics))))]
            if not adaptive and any(j>=i for i,refs in enumerate(dependencies) for j in refs):raise DenseLayoutError('Fixed grid source order conflicts with after dependencies')
        else:choices=[dict(regions=[dict(index=0,x=0,y=0,width=width,height=height)],family='flat',order=[0])]
        root={'width':width,'available_height':height,'panels':group['panels'],'profiles':{},'choices':choices,'adaptive':adaptive,'selected':[]}
        specs={}
        for candidate in choices:
            for r in candidate['regions']:specs.setdefault((r['index'],round(r['width'],5)),r)
        for (ti,_),r in specs.items():
            topic=topics[ti] if topics else None;ids=topic['indices'] if topic else list(range(len(group['panels'])))
            ci=len(contexts);w=r['width']-2*padding if topic else width
            h=(height if adaptive else r['height'])-2*padding if topic else height
            caps=[h*f for f in (1,.58,.4,.28,.19,.13,.085,.055)] if adaptive else [h*f for f in (1,.58,.4,.28,.19,.13,.085)]
            context=dict(root=gi,topic=topic,rect=r,width=w,height=h,caps=caps,ids=ids,config=cfg,panels=[group['panels'][i] for i in ids],cols=[4,6,8,12] if adaptive else list(range(2,13)))
            contexts.append(context);root['profiles'][(ti,round(r['width'],5))]=ci
            if topic:
                title='{\\centering\\bfseries\\color{ThemeAccent}'+topic['title_tex']+'\\par}'
                body.append(rf'\typeout{{HD-START: title-{ci}}}'+'\n'+r'\setbox\DenseBox=\hbox{'+_box(title,w,cfg['fontsize']+1.3)+'}\n'+rf'\typeout{{HD-TITLE: {ci}:\the\dimexpr\ht\DenseBox+\dp\DenseBox\relax}}')
            for pi,panel in enumerate(context['panels']):
                for mi,formula in enumerate(panel.get('formulas',[])):
                    # Natural math boxes are an audit; actual width acceptance is
                    # still decided by the fully typeset panel (including tags).
                    if any(token in formula['text'] for token in (r'\tag',r'\label',r'\begin{equation')):continue
                    style=r'\displaystyle ' if formula['display'] else r'\textstyle '
                    content=rf'\fontsize{{{cfg["fontsize"]}}}{{{cfg["fontsize"]*1.22}}}\selectfont $'+style+formula['text']+'$'
                    body.append(rf'\typeout{{HD-START: math-{ci}-{pi}-{mi}}}'+'\n'+r'\setbox\DenseBox=\hbox{'+content+'}\n'+rf'\typeout{{HD-MATH: {ci}:{pi}:{mi}:\the\wd\DenseBox,\the\ht\DenseBox,\the\dp\DenseBox}}')
                for col in context['cols']:
                    pw=(w+gap)*col/12-gap-2*padding
                    for li,cap in enumerate(caps):
                        if li and panel['kind']!='visual':continue
                        for flow,content in sorted(panel['variants'].items()):
                            key=f'{ci}:{pi}:{col}:{flow}_{li}'
                            body.append(r'\typeout{HD-START: '+key+'}\n'+r'\setbox\DenseBox=\hbox{'+_box(content,pw,cfg['fontsize'],cap)+'}\n'+r'\typeout{HD-SIZE: '+key+r':\the\dimexpr\ht\DenseBox+\dp\DenseBox\relax}')
        roots.append(root)
    log=compile_probe('\n'.join(body)+'\n'+r'\null')
    measured={};image_metrics={};bad=set();current=None;title_heights={};math_metrics={}
    for line in log.splitlines():
        if line.startswith('HD-START: '):current=line.removeprefix('HD-START: ').strip()
        if 'Overfull \\hbox' in line and current:bad.add(current)
        m=re.search(r'HD-SIZE: (\d+:\d+:\d+:\w+):([\d.]+)pt',line)
        if m:measured[m[1]]=float(m[2])+2*padding+.7
        m=re.search(r'HD-TITLE: (\d+):([\d.]+)pt',line)
        if m:title_heights[int(m[1])]=float(m[2])+padding
        m=re.search(r'HD-MATH: (\d+):(\d+):(\d+):([\d.]+)pt,([\d.]+)pt,([\d.]+)pt',line)
        if m:math_metrics[(int(m[1]),int(m[2]),int(m[3]))]=dict(width=float(m[4]),height=float(m[5]),depth=float(m[6]),unit='TeX pt')
        im=re.search(r'HD-IMAGE: ([\d.]+)pt,([\d.]+)pt',line)
        if im and current:
            iw,ih=map(float,im.groups());area,maxh,ratio=image_metrics.get(current,(0,0,0));image_metrics[current]=(area+iw*ih,max(maxh,ih),max(ratio,iw/max(ih,.001)))
    for ci,ctx in enumerate(contexts):
        cfg=ctx['config'];w=ctx['width'];gap=cfg['gap']/_PT_TO_MM;caps=ctx['caps'];topic=ctx['topic']
        ctx['title_height']=title_heights.get(ci,0);ctx['layers']=[];ctx['title_bad']=f'title-{ci}' in bad
        ctx['aspect']=max((v[2] for k,v in image_metrics.items() if k.startswith(f'{ci}:')),default=1)
        for li,cap in enumerate(caps):
            panels=[]
            for pi,panel in enumerate(ctx['panels']):
                sizes={};areas={};image_areas={}
                for col in ctx['cols']:
                    sizes[str(col)]={};areas[str(col)]={};image_areas[str(col)]={};pw=(w+gap)*col/12-gap
                    for flow in panel['variants']:
                        level=li if panel['kind']=='visual' else 0;key=f'{ci}:{pi}:{col}:{flow}_{level}'
                        if key not in measured:raise DenseLayoutError('Incomplete measurement for '+key)
                        if flow=='beside' and 'stack' in panel['variants'] and ((pw-2*padding)*.43<cfg['fontsize']*6 or image_metrics.get(key,(0,0,0))[2]>3):continue
                        if key not in bad:
                            sizes[str(col)][flow]=measured[key]
                            if key in image_metrics:
                                areas[str(col)][flow]=min(pw*measured[key],image_metrics[key][0]+panel['text_units']*cfg['fontsize']**2*1.22)
                                image_areas[str(col)][flow]=image_metrics[key][0]
                image_count=max(v.count('\\includegraphics') for v in panel['variants'].values())
                panels.append(dict(sizes=sizes,areas=areas,imageAreas=image_areas,imageCount=image_count,weight=panel['weight'],kind=panel['kind']))
            ctx['layers'].append(panels)
        ctx['formulas']=[dict(panel_id=panel['id'],**f,**math_metrics.get((ci,pi,mi),{'measurement':'panel only'})) for pi,panel in enumerate(ctx['panels']) for mi,f in enumerate(panel.get('formulas',[]))]
    cache={}
    def fit(ci,slot_height):
        key=(ci,round(slot_height,5))
        if key in cache:return cache[key]
        ctx=contexts[ci];cfg=ctx['config'];w=ctx['width'];gap=cfg['gap']/_PT_TO_MM;topic=ctx['topic']
        h=slot_height-2*padding-ctx['title_height']-gap*.5 if topic else slot_height
        result=None
        if h>0 and not ctx['title_bad']:
            for li,panels in enumerate(ctx['layers']):
                try:plan=solve(panels,w,h,gap,topic['layout'] if topic else cfg['layout'],cfg['seed'])
                except DenseLayoutError:continue
                plan=grow(plan,ctx['layers'][:li+1],li,w,h,gap)
                plan.update(width=w,available_height=h,image_caps=ctx['caps'],fontsize=cfg['fontsize'],gap=gap,panel_ids=[p['id'] for p in ctx['panels']],measurements=panels,formulas=ctx['formulas'])
                result=dict(plan=plan,ink=topic_search.ink_area(plan,ctx['layers'],w,gap),aspect=ctx['aspect'],images=topic_search.image_quality(plan,ctx['layers'],w,gap));break
        cache[key]=result;return result
    for gi,root in enumerate(roots):
        successful=[];failed=set()
        for candidate in root['choices']:
            results=[];selection=[]
            for r in candidate['regions']:
                ci=root['profiles'][(r['index'],round(r['width'],5))];info=fit(ci,r['height'])
                if info is None:failed.add(contexts[ci]['topic']['title'] if contexts[ci]['topic'] else str(gi+1));break
                results.append(info);selection.append(dict(contexts[ci],rect=r,plan=info['plan']))
            if len(results)==len(candidate['regions']):
                successful.append((topic_search.score(candidate,results,width,height),candidate,selection))
        if not successful:
            raise DenseLayoutError(('Dense topic ' if len(failed)==1 else 'Dense topics ')+', '.join(repr(t) for t in sorted(failed))+': no layout fits. Adjust text, explicitly break a wide formula or relax outer constraints; no content was removed.')
        successful.sort(key=lambda item:-item[0]);rating,choice,selection=successful[0]
        root.update(selected=selection,outer_family=choice['family'],reading_order=choice['order'],outer_score=rating,candidate_scores=[dict(family=c['family'],order=c['order'],score=sc) for j,(sc,c,_) in enumerate(successful) if not any(prev[1]['family']==c['family'] for prev in successful[:j])][:10])
    plans=[];replacements=[]
    for gi,root in enumerate(roots):
        contexts_here=root['selected'];hierarchical=contexts_here[0]['topic'] is not None
        # Center the selected content as a rigid group, after packing and growth.
        # This preserves internal gaps, reading order and topic ownership.
        for ctx in contexts_here:
            plan=ctx['plan'];items=plan['placements']
            left=min(p['x'] for p in items);top=min(p['y'] for p in items)
            used_width=max(p['x']+p['width'] for p in items)-left
            used_height=max(p['y']+p['height'] for p in items)-top
            ox=max(0,(ctx['width']-used_width)/2)-left
            oy=max(0,(plan['available_height']-used_height)/2)-top
            plan.update(content_height=used_height,content_offset=dict(x=ox,y=oy),height=plan['available_height'],placements=[dict(p,x=p['x']+ox,y=p['y']+oy) for p in items])
        plan_height=height
        commands=[r'\noindent\begin{tikzpicture}[x=1pt,y=-1pt]',rf'\path[use as bounding box] (0,0) rectangle ({width:.5f},{plan_height:.5f});'];topic_plans=[]
        for ctx in contexts_here:
            cfg=ctx['config'];plan=ctx['plan'];topic=ctx['topic'];r=ctx['rect'];gap=plan['gap'];dx=0;dy=0
            if topic:
                dx=r['x']+padding;dy=r['y']+padding+ctx['title_height']+gap*.5
                commands += [rf'\path[fill=ThemeAccent!2!white,draw=ThemeAccent!35,line width=.3pt] ({r["x"]:.5f},{r["y"]:.5f}) rectangle ({r["x"]+r["width"]:.5f},{r["y"]+r["height"]:.5f});',rf'\path[fill=ThemeAccent!10!white,draw=none] ({r["x"]:.5f},{r["y"]:.5f}) rectangle ({r["x"]+r["width"]:.5f},{r["y"]+padding+ctx["title_height"]:.5f});']
                commands.append(rf'\node[anchor=north west,inner sep=0pt] at ({dx:.5f},{r["y"]+padding:.5f}) {{'+_box('{\\centering\\bfseries\\color{ThemeAccent}'+topic['title_tex']+'\\par}',ctx['width'],cfg['fontsize']+1.3)+'};')
                topic_plans.append(dict(id=topic['id'],title=topic['title'],rect=r,body=dict(x=dx,y=dy,width=ctx['width'],height=plan['available_height']),plan=plan))
            for p in plan['placements']:
                panel=ctx['panels'][p['index']];x=p['x']+dx;y=p['y']+dy;pw=p['width'];ph=p['height']
                commands.append(rf'\path[fill=ThemeAccent!3!white,draw=none] ({x:.5f},{y:.5f}) rectangle ({x+pw:.5f},{y+ph:.5f});')
                commands.append(rf'\node[anchor=north west,inner sep=0pt] at ({x+padding:.5f},{y+padding:.5f}) {{'+_box(panel['variants'][p['flow']],pw-2*padding,cfg['fontsize'],ctx['caps'][p['level']])+'};')
            if not topic:plans.append(plan)
        if hierarchical:plans.append(dict(family='topics',width=width,height=height,topics=topic_plans,outer_family=root['outer_family'],reading_order=root['reading_order'],outer_score=root['outer_score'],candidate_scores=root['candidate_scores']))
        commands.append(r'\end{tikzpicture}');replacements.append('\n'.join(commands))
    for match,replacement in reversed(list(zip(matches,replacements))):tex=tex[:match.start()]+replacement+tex[match.end():]
    audit='%HYPO-DENSE-PLAN '+json.dumps(plans,ensure_ascii=True,separators=(',',':'))+'\n'
    path.write_text(audit+tex,encoding='utf-8')
