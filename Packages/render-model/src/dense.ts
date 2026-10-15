/** Renderer-independent measured packing. Keep parity with hypolatex/dense_layout.py. */
import { denseTopicRegions } from './dense-topics';
import { denseTopicCandidates, denseTopicScore, type TopicCandidate } from './topic-search';
export interface DensePanelMeasure { sizes: Record<string, Record<string, number>>; areas?: Record<string,Record<string,number>>; imageAreas?: Record<string,Record<string,number>>; imageCount?:number; weight?: number; kind?: string }
export interface DensePlacement { index: number; x: number; y: number; width: number; height: number; flow: string; level?: number }
export interface DensePlan { family: string; score: number; height: number; placements: DensePlacement[]; content_height?:number; content_offset?:{x:number;y:number} }

export function solveDenseLayout(panels: DensePanelMeasure[], width: number, height: number, gap: number, layout = "auto", seed = 0): DensePlan {
  if (!panels.length || panels.length > 24 || ![width,height,gap].every(Number.isFinite) || width <= gap*6 || height <= 0 || gap < 0)
    throw new Error("dense requires 1..24 panels and a positive usable area");
  if (!["auto","rows","columns","mosaic"].includes(layout)) throw new Error("unknown dense layout");
  const unit=(width+gap)/12;
  const textAreas=panels.map(panel=>Math.min(...Object.entries(panel.sizes).flatMap(([col,values])=>Object.values(values).filter(h=>Number.isFinite(h)&&h>0).map(h=>(unit*Number(col)-gap)*h)),Infinity));
  const compositions=(total:number,count:number,min=2):number[][]=>{
    if(count===1)return total>=min?[[total]]:[];
    const out:number[][]=[];
    for(let n=min;n<=total-min*(count-1);n++) for(const tail of compositions(total-n,count-1,min))out.push([n,...tail]);
    return out;
  };
  const best=(index:number,col:number):[number,string]=>{
    const values=Object.entries(panels[index]!.sizes[String(col)]??{}).filter(([,h])=>Number.isFinite(h)&&h>0).sort((a,b)=>a[1]-b[1]||a[0].localeCompare(b[0]));
    return values.length?[values[0]![1],values[0]![0]]:[Infinity,"stack"];
  };
  const rank=(items:DensePlacement[],used:number)=>{
    const area=items.reduce((s,p)=>s+(panels[p.index]!.kind==='visual'?(panels[p.index]!.areas?.[String(Math.round((p.width+gap)/unit))]?.[p.flow]??p.width*p.height):Math.min(p.width*p.height,textAreas[p.index]!*1.1)),0),voidArea=width*used-area;
    const imbalance=items.reduce((s,p)=>s+(panels[p.index]!.kind==="visual"?Math.max(0,area/items.length*(panels[p.index]!.weight??1)*.22-p.width*p.height):0),0);
    const alignment=items.reduce((s,p)=>s+p.width*p.width/Math.max(.25,panels[p.index]!.weight??1),0);
    return area-.65*voidArea-2*imbalance-.02*alignment;
  };
  type State={height:number;placements:DensePlacement[]};
  const order=(a:State,b:State)=>rank(b.placements,b.height)-rank(a.placements,a.height)||a.height-b.height;
  const memo=new Map<string,State[]>();
  const rows=(ids:number[],columns=12):State[]=>{
    const key=ids.join(',')+':'+columns;if(memo.has(key))return memo.get(key)!;
    const buckets=new Map<number,State[]>([[0,[{height:0,placements:[]}]]]);const done:State[]=[];
    for(let pos=0;pos<ids.length;pos++){
      for(const state of (buckets.get(pos)??[]).sort(order).slice(0,24)){
        for(let count=1;count<=Math.min(4,ids.length-pos);count++) for(const widths of compositions(columns,count)){
          const hs=widths.map((col,j)=>best(ids[pos+j]!,col)),rowh=Math.max(...hs.map(x=>x[0])),y=state.height+(state.placements.length?gap:0);
          if(y+rowh>height+1e-6)continue;
          let x=0;const next:State={height:y+rowh,placements:[...state.placements]};
          widths.forEach((col,j)=>{const [h,flow]=hs[j]!;const w=unit*col-gap;next.placements.push({index:ids[pos+j]!,x,y,width:w,height:h,flow});x+=w+gap;});
          if(pos+count===ids.length)done.push(next);else buckets.set(pos+count,[...(buckets.get(pos+count)??[]),next]);
        }
      }
      for(const [k,value] of buckets)if(k>pos&&value.length>400)buckets.set(k,value.sort(order).slice(0,80));
    }
    const result=done.sort(order).slice(0,4);memo.set(key,result);return result;
  };
  const ids=panels.map((_,i)=>i);const candidates:DensePlan[]=[];
  if(["auto","rows"].includes(layout))for(const s of rows(ids))candidates.push({...s,score:rank(s.placements,s.height),family:"rows"});
  const cuts=(n:number,k:number,start=1):number[][]=>{
    if(k===0)return [[]];const out:number[][]=[];
    for(let i=start;i<n;i++)for(const tail of cuts(n,k-1,i+1))out.push([i,...tail]);return out;
  };
  if(["auto","columns","mosaic"].includes(layout))for(let count=1;count<=Math.min(3,ids.length);count++){
    for(const cut of cuts(ids.length,count-1))for(const widths of compositions(12,count,3)){
      if(ids.length>12&&cut.some((c,j)=>Math.abs(c-ids.length*(j+1)/count)>2))continue;
      const boundaries=[0,...cut,ids.length];let x=0,maxh=0,valid=true;const placed:DensePlacement[]=[];
      for(let group=0;group<count;group++){
        const partIds=ids.slice(boundaries[group],boundaries[group+1]),col=widths[group]!;let h=0,part:DensePlacement[]=[];
        if(layout==="mosaic"){
          const option=rows(partIds,col)[0];if(!option){valid=false;break;}h=option.height;part=option.placements;
        }else{
          for(const index of partIds){const [ph,flow]=best(index,col);if(part.length)h+=gap;part.push({index,x:0,y:h,width:unit*col-gap,height:ph,flow});h+=ph;}
          if(h>height+1e-6){valid=false;break;}
        }
        placed.push(...part.map(p=>({...p,x:p.x+x})));maxh=Math.max(maxh,h);x+=unit*col;
      }
      if(valid)candidates.push({score:rank(placed,maxh),family:layout==="mosaic"?"mosaic":"columns",placements:placed,height:maxh});
    }
  }
  if(layout==='auto'){try{candidates.push(solveDenseLayout(panels,width,height,gap,'mosaic',0));}catch{/* Try all families before reporting no fit. */}}
  if(!candidates.length)throw new Error("No dense layout fits all panels. Shorten descriptions, choose a smaller fontsize, or move a panel; no content was removed.");
  candidates.sort((a,b)=>b.score-a.score||a.family.localeCompare(b.family)||a.height-b.height);
  const close=candidates.filter(c=>c.score>=candidates[0]!.score-Math.abs(candidates[0]!.score)*.06).slice(0,8);
  return close[((seed%close.length)+close.length)%close.length]!;
}

/** Self-contained browser entry: also serialized as a CSP-hashed export script. */
export async function layoutDenseSlides(root: ParentNode, solver: typeof solveDenseLayout = solveDenseLayout, grower: typeof growDensePlan = growDensePlan, regionMaker:typeof denseTopicRegions=denseTopicRegions, candidateMaker:typeof denseTopicCandidates=denseTopicCandidates, scoreMaker:typeof denseTopicScore=denseTopicScore): Promise<void> {
  const containers=Array.from(root.querySelectorAll<HTMLElement>('.hd-dense')).filter(el=>{const parent=el.parentElement?.closest('.hd-dense');return !parent||!root.contains(parent);});
  if(!containers.length)return;
  const commit=(container:HTMLElement,plan:DensePlan,caps:number[],available:number)=>{
    const panels=Array.from(container.querySelectorAll<HTMLElement>(':scope > .hd-panel'));
      const left=Math.min(...plan.placements.map(p=>p.x)),top=Math.min(...plan.placements.map(p=>p.y));
      const usedWidth=Math.max(...plan.placements.map(p=>p.x+p.width))-left,usedHeight=Math.max(...plan.placements.map(p=>p.y+p.height))-top;
      const x=Math.max(0,(container.clientWidth-usedWidth)/2)-left,y=Math.max(0,(available-usedHeight)/2)-top;
      Object.assign(plan,{height:available,content_height:usedHeight,content_offset:{x,y},placements:plan.placements.map(p=>({...p,x:p.x+x,y:p.y+y}))});
      container.style.height=`${plan.height}px`;container.dataset.layoutFamily=plan.family;
      for(const p of plan.placements){const el=panels[p.index]!;el.style.setProperty('--hd-image-height',`${caps[p.level??0]}px`);el.dataset.resolvedFlow=p.flow;Object.assign(el.style,{visibility:'visible',left:`${p.x}px`,top:`${p.y}px`,width:`${p.width}px`,height:`${p.height}px`});}
      container.dataset.denseStatus='ready';container.dataset.layoutPlan=JSON.stringify(plan);
      const transform=container.getBoundingClientRect().width/container.clientWidth;
      container.dataset.formulaMetrics=JSON.stringify(Array.from(container.querySelectorAll<HTMLElement>('.katex')).map(math=>{
        const bases=Array.from(math.querySelectorAll<HTMLElement>('.katex-html>.base,.katex-html>.tag'));
        const boxes=(bases.length?bases:[math]).map(el=>el.getBoundingClientRect());
        return {panel:math.closest('.hd-panel')?.id,source:math.querySelector('annotation')?.textContent,display:!!math.closest('.katex-display'),width:(Math.max(...boxes.map(b=>b.right))-Math.min(...boxes.map(b=>b.left)))/transform,height:(Math.max(...boxes.map(b=>b.bottom))-Math.min(...boxes.map(b=>b.top)))/transform,unit:'CSS px'};
      }));
  };
  await document.fonts.ready;
  for(const container of containers){
    if(container.dataset.denseStatus==='measuring'){container.dataset.denseDirty='true';continue;}
    container.dataset.denseStatus='measuring';container.querySelector(':scope > .hd-dense-error')?.remove();
    const panels=Array.from(container.querySelectorAll<HTMLElement>(':scope > .hd-panel'));
    const topics=Array.from(container.querySelectorAll<HTMLElement>(':scope > .hd-topic'));
    try{
      const numeric=(key:string,fallback:number,min:number,max:number)=>{const n=Number(container.dataset[key]??fallback);if(!Number.isFinite(n)||n<min||n>max)throw new Error(`dense ${key} is invalid`);return n;};
      const width=container.clientWidth;if(width<=0){container.dataset.denseStatus='pending';continue;}
      const scale=Number(container.dataset.canvasScale)||width/400,gap=numeric('gap',1.5,.5,6)*scale*400/142,padding=2*scale;
      const fontsize=numeric('fontsize',7,4,14)*scale,seed=numeric('seed',0,0,1000000);
      if(!Number.isInteger(seed))throw new Error('dense seed must be an integer');
      const section=container.closest<HTMLElement>('section[data-theme],.hd-slide-frame');
      let available=width*.48;
      if(section){const sr=section.getBoundingClientRect(),cr=container.getBoundingClientRect();const transform=sr.width/section.offsetWidth;
        if(transform>0)available=Math.min(available,(sr.bottom-cr.top)/transform-32*scale);}
      if(container.dataset.availableHeight)available=Number(container.dataset.availableHeight);
      if(topics.length&&!Number(container.dataset.columns??0)&&!container.dataset.columnWeights){
        if(panels.length)throw new Error('Do not mix topics and loose panels');
        const ids=topics.map((t,i)=>t.dataset.topicId||`topic-${i+1}`);
        if(new Set(ids).size!==ids.length)throw new Error('Topic ids must be unique');
        const after=topics.map(t=>(t.dataset.after??'').split(',').map(x=>x.trim()).filter(Boolean).map(id=>{const index=ids.indexOf(id);if(index<0)throw new Error(`Unknown topic dependency: ${id}`);return index;}));
        const choices=candidateMaker(topics.length,width,available,gap*1.5,container.dataset.topicOrder??'auto',after);
        type Profile={topic:HTMLElement;body:HTMLElement;titleHeight:number;width:number;caps:number[];measured:DensePanelMeasure[][];aspect:number};
        const profiles=new Map<string,Profile>();const profileKey=(index:number,w:number)=>`${index}:${w.toFixed(5)}`;
        container.style.height=`${available}px`;
        for(const candidate of choices)for(const rect of candidate.regions){
          const key=profileKey(rect.index,rect.width);if(profiles.has(key))continue;
          const topic=topics[rect.index]!,title=topic.querySelector<HTMLElement>(':scope>.hd-topic-title')!,body=topic.querySelector<HTMLElement>(':scope>.hd-topic-body')!;
          Object.assign(topic.style,{position:'absolute',visibility:'hidden',left:'0px',top:'0px',width:`${rect.width}px`,height:`${available}px`,padding:`${padding}px`});
          title.style.fontSize=`${fontsize+1.3*scale}px`;
          body.style.marginTop=`${gap*.5}px`;body.dataset.canvasScale=String(scale);body.dataset.availableHeight=String(available-2*padding);
          for(const attr of ['gap','fontsize','seed'] as const)body.dataset[attr]=container.dataset[attr]??String(attr==='gap'?1.5:attr==='fontsize'?7:0);
          body.dataset.layout??=container.dataset.layout??'auto';body.dataset.measureOnly='true';body.dataset.panelColumns='4,6,8,12';
          await layoutDenseSlides(topic,solver,grower,regionMaker,candidateMaker,scoreMaker);
          if(body.dataset.denseStatus==='error')throw new Error(`Topic ${title.textContent}: ${body.querySelector('.hd-dense-error')?.textContent}`);
          const data=JSON.parse(body.dataset.denseMeasurement!);delete body.dataset.denseMeasurement;delete body.dataset.measureOnly;
          const aspect=Math.max(1,...Array.from(body.querySelectorAll<HTMLImageElement>('img')).map(im=>im.naturalWidth/im.naturalHeight));
          profiles.set(key,{topic,body,titleHeight:title.offsetHeight,width:data.width,caps:data.caps,measured:data.measured,aspect});
        }
        type Fit={plan:DensePlan;ink:number;aspect:number;images:{area:number;weight:number}[];profile:Profile};
        const fits=new Map<string,Fit|null>();
        const attempt=(rect:{index:number;width:number;height:number})=>{
          const pk=profileKey(rect.index,rect.width),key=pk+':'+rect.height.toFixed(5);if(fits.has(key))return fits.get(key)!;
          const p=profiles.get(pk)!,room=rect.height-2*padding-p.titleHeight-gap*.5-2;
          let found:Fit|null=null;
          if(room>0)for(let level=0;level<p.caps.length;level++){
            try{
              let plan=solver(p.measured[level]!,p.width,room,gap,p.body.dataset.layout??'auto',seed);
              plan=grower(plan,p.measured,level,p.width,room,gap);
              const unit=(p.width+gap)/12;
              const ink=plan.placements.reduce((sum,q)=>{const panel=p.measured[q.level??level]![q.index]!,col=String(Math.round((q.width+gap)/unit));
                if(panel.kind==='visual')return sum+(panel.areas?.[col]?.[q.flow]??q.width*q.height);
                const least=Math.min(...Object.entries(panel.sizes).flatMap(([c,fs])=>Object.values(fs).map(h=>(unit*Number(c)-gap)*h)));return sum+Math.min(q.width*q.height,least*1.1);
              },0);
              const images=plan.placements.flatMap(q=>{const panel=p.measured[q.level??level]![q.index]!,count=panel.imageCount??0,col=String(Math.round((q.width+gap)/unit));return Array.from({length:count},()=>({area:(panel.imageAreas?.[col]?.[q.flow]??0)/count,weight:panel.weight??1}));});
              found={plan,ink,aspect:p.aspect,images,profile:p};break;
            }catch{/* All content must fit before this candidate can be ranked. */}
          }
          fits.set(key,found);return found;
        };
        const ranked:{score:number;choice:TopicCandidate;fits:Fit[]}[]=[];
        for(const choice of choices){const fs=choice.regions.map(attempt);if(fs.every((f):f is Fit=>f!==null))ranked.push({score:scoreMaker(choice,fs,width,available),choice,fits:fs});}
        ranked.sort((a,b)=>b.score-a.score);
        if(!ranked.length)throw new Error('No outer topic layout fits all content. Adjust a long formula or text; no topic content was moved to another topic.');
        const best=ranked[0]!;
        for(let j=0;j<best.choice.regions.length;j++){
          const rect=best.choice.regions[j]!,f=best.fits[j]!,p=f.profile;
          Object.assign(p.topic.style,{visibility:'visible',left:`${rect.x}px`,top:`${rect.y}px`,width:`${rect.width}px`,height:`${rect.height}px`});
          p.body.dataset.availableHeight=String(rect.height-2*padding-p.titleHeight-gap*.5-2);commit(p.body,f.plan,p.caps,Number(p.body.dataset.availableHeight));
        }
        container.dataset.denseStatus='ready';container.dataset.layoutFamily=best.choice.family;
        container.dataset.layoutPlan=JSON.stringify({family:'topics',outer_family:best.choice.family,reading_order:best.choice.order,score:best.score,height:available,topics:best.choice.regions.map((r,i)=>({...r,title:topics[r.index]!.querySelector('.hd-topic-title')!.textContent,plan:best.fits[i]!.plan})),candidate_scores:ranked.filter((r,i)=>ranked.findIndex(x=>x.choice.family===r.choice.family)===i).slice(0,10).map(r=>({family:r.choice.family,order:r.choice.order,score:r.score}))});
        continue;
      }
      if(topics.length){
        if(panels.length)throw new Error('Do not mix topics and loose panels');
        const ids=topics.map((t,i)=>t.dataset.topicId||`topic-${i+1}`);
        topics.forEach((t,i)=>{for(const ref of (t.dataset.after??'').split(',').map(s=>s.trim()).filter(Boolean)){const j=ids.indexOf(ref);if(j<0||j>=i)throw new Error('Fixed grid source order conflicts with after dependencies');}});
        const regions=regionMaker(topics.length,width,available,gap*1.5,Number(container.dataset.columns??0),container.dataset.columnWeights??'');
        container.style.height=`${available}px`;
        for(const rect of regions){
          const topic=topics[rect.index]!,title=topic.querySelector<HTMLElement>(':scope>.hd-topic-title')!,body=topic.querySelector<HTMLElement>(':scope>.hd-topic-body')!;
          Object.assign(topic.style,{position:'absolute',left:`${rect.x}px`,top:`${rect.y}px`,width:`${rect.width}px`,height:`${rect.height}px`,padding:`${padding}px`});
          title.style.fontSize=`${fontsize+1.3*scale}px`;
          const room=topic.clientHeight-2*padding-title.offsetHeight-gap*.5;
          if(room<=0)throw new Error(`Topic ${title.textContent}: title consumes region`);
          body.style.marginTop=`${gap*.5}px`;body.dataset.canvasScale=String(scale);body.dataset.availableHeight=String(room);
          delete body.dataset.measureOnly;delete body.dataset.panelColumns;delete body.dataset.denseMeasurement;
          for(const attr of ['gap','fontsize','seed'] as const)body.dataset[attr]=container.dataset[attr]??String(attr==='gap'?1.5:attr==='fontsize'?7:0);
          body.dataset.layout??=container.dataset.layout??'auto';
          await layoutDenseSlides(topic,solver,grower,regionMaker,candidateMaker,scoreMaker);
          if(body.dataset.denseStatus!=='ready')throw new Error(`Topic ${title.textContent}: ${body.querySelector('.hd-dense-error')?.textContent??'layout pending'}`);
        }
        container.dataset.denseStatus='ready';container.dataset.layoutFamily='topics';
        container.dataset.layoutPlan=JSON.stringify({family:'topics',height:available,topics:regions.map(r=>({...r,title:topics[r.index]!.querySelector('.hd-topic-title')!.textContent,plan:JSON.parse(topics[r.index]!.querySelector<HTMLElement>('.hd-topic-body')!.dataset.layoutPlan!)}))});
        continue;
      }
      const images=Array.from(container.querySelectorAll<HTMLImageElement>('img'));images.forEach(i=>{i.loading='eager';});
      await Promise.all(images.map(i=>i.decode()));
      if(!container.isConnected)continue;
      if(container.querySelector('.hd-resource-blocked,.hd-missing'))throw new Error('dense picture unavailable');
      if(container.querySelector('.katex-error'))throw new Error('Formula could not be rendered; fix its syntax before laying out the topic');
      const caps=[available,available*.58,available*.4,available*.28,available*.19,available*.13,available*.085];
      const measured:DensePanelMeasure[][]=caps.map(()=>[]);
      for(const panel of panels){
        const content=panel.querySelector<HTMLElement>(':scope > .hd-panel-content')!;
        if(!content)throw new Error('dense panel content missing');
        const children=Array.from(content.children);
        children.forEach(el=>el.classList.remove('hd-panel-visual','hd-panel-description'));
        const visuals=children.filter(el=>el.matches('figure,.hd-figure,.hd-table,.hd-controlled-table,.hd-table-scroll,table')||(el.tagName==='P'&&el.children.length===1&&el.firstElementChild?.tagName==='IMG'));
        delete content.dataset.paired;
        if(visuals.length===1&&children.length>1&&children[0]===visuals[0]){
          children.forEach(child=>child.classList.add(child===visuals[0]?'hd-panel-visual':'hd-panel-description'));
          content.dataset.paired='true';
        }
        const desired=panel.dataset.flow??'auto';
        if(!['auto','stack','beside'].includes(desired))throw new Error('invalid panel flow');
        if(desired==='beside'&&!content.dataset.paired)throw new Error('beside panel requires one picture/table and description');
        const wide=Array.from(panel.querySelectorAll<HTMLImageElement>('img')).some(img=>img.naturalWidth/img.naturalHeight>3);
        const gallery=visuals.length>=2&&visuals.length<=4&&children.length===visuals.length*2&&children.every((el,i)=>i%2===1?visuals.includes(el):el.tagName==='P'&&!visuals.includes(el));
        children.forEach((el,i)=>{(el as HTMLElement).style.setProperty('--hd-gallery-column',String(Math.floor(i/2)+1));(el as HTMLElement).style.setProperty('--hd-gallery-row',String(i%2+1));});
        content.style.setProperty('--hd-gallery-count',String(visuals.length));
        const flows=desired==='auto'?(gallery?['stack','gallery']:content.dataset.paired&&!wide?['stack','beside']:['stack']):[desired];
        const weight=Number(panel.dataset.weight??1);if(!Number.isFinite(weight)||weight<.25||weight>4)throw new Error('invalid panel weight');
        const textUnits=Array.from(panel.textContent??'').reduce((sum,ch)=>sum+((ch.codePointAt(0)??0)>255?1:.52),0);
        const shapes:Record<string,Record<string,number>>[]=caps.map(()=>({}));
        const areas:Record<string,Record<string,number>>[]=caps.map(()=>({}));
        const imageAreas:Record<string,Record<string,number>>[]=caps.map(()=>({}));
        Object.assign(panel.style,{position:'absolute',visibility:'hidden',left:'0px',top:'0px',height:'auto',fontSize:`${fontsize}px`,padding:`${padding}px`});
        for(const col of (container.dataset.panelColumns?container.dataset.panelColumns.split(',').map(Number):Array.from({length:11},(_,i)=>i+2))){
          panel.style.width=`${(width+gap)*col/12-gap}px`;
          caps.forEach((cap,ci)=>{shapes[ci]![String(col)]={};areas[ci]![String(col)]={};imageAreas[ci]![String(col)]={};panel.style.setProperty('--hd-image-height',`${cap}px`);
            for(const flow of flows){panel.dataset.resolvedFlow=flow;
              if(desired==='auto'&&flow==='beside'&&(panel.clientWidth-2*padding)*.43<fontsize*6)continue;
              const overflow=Array.from(panel.querySelectorAll<HTMLElement>('p,table,pre,.katex-display,.katex')).some(el=>el.scrollWidth>el.clientWidth+1&&el.clientWidth>0);
              if(!overflow){const h=panel.offsetHeight+.7*scale;shapes[ci]![String(col)]![flow]=h;
                let area=0,maxh=0;panel.querySelectorAll<HTMLImageElement>('img').forEach(img=>{const iw=Math.min(img.clientWidth,img.clientHeight*img.naturalWidth/img.naturalHeight),ih=iw*img.naturalHeight/img.naturalWidth;area+=iw*ih;maxh=Math.max(maxh,ih);});
                areas[ci]![String(col)]![flow]=Math.min(panel.clientWidth*h,area+textUnits*fontsize*fontsize*1.22);
                imageAreas[ci]![String(col)]![flow]=area;
              }}
          });
        }
        caps.forEach((_,ci)=>measured[ci]!.push({sizes:shapes[ci]!,areas:areas[ci]!,imageAreas:imageAreas[ci]!,imageCount:panel.querySelectorAll('img').length,weight,kind:panel.querySelector('img')?'visual':'text'}));
      }
      if(container.dataset.measureOnly){container.dataset.denseMeasurement=JSON.stringify({width,caps,measured});container.dataset.denseStatus='measured';continue;}
      let plan:DensePlan|undefined,chosenLevel=0;
      for(let ci=0;ci<caps.length;ci++){try{plan=solver(measured[ci]!,width,available,gap,container.dataset.layout??'auto',seed);chosenLevel=ci;break;}catch(error){if(ci===caps.length-1)throw error;}}
      if(!plan)throw new Error('No dense layout fits');
      plan=grower(plan,measured,chosenLevel,width,available,gap);
      commit(container,plan,caps,available);
    }catch(error){
      container.style.height='auto';for(const p of panels)Object.assign(p.style,{position:'relative',visibility:'visible',width:'auto',height:'auto',left:'auto',top:'auto'});
      for(const t of topics)Object.assign(t.style,{position:'relative',visibility:'visible',width:'auto',height:'auto',left:'auto',top:'auto'});
      container.dataset.denseStatus='error';const message=document.createElement('div');message.className='hd-dense-error';message.setAttribute('role','alert');message.textContent=String(error instanceof Error?error.message:error);container.prepend(message);
    }finally{
      if(container.dataset.denseDirty&&container.isConnected){
        delete container.dataset.denseDirty;container.dataset.denseStatus='pending';
        requestAnimationFrame(()=>{void layoutDenseSlides(root,solver,grower,regionMaker,candidateMaker,scoreMaker);});
      }
    }
  }
}

export const denseCss = `
.marpit section:has(.hd-dense){justify-content:flex-start;padding:36px 50px 30px}
.marpit section:has(.hd-dense)>h3{margin:0 0 18px}
.hd-slide-body:has(>.hd-dense){padding:18px 44px}
.hd-dense{position:relative;display:block;width:100%;box-sizing:border-box;line-height:1.22}
.hd-topic{box-sizing:border-box;border:1px solid #aab1bd;background:#fafafa;margin:0;overflow:visible}
.hd-dense>.hd-topic>.hd-topic-title{display:block;font-weight:bold;line-height:1.22;margin:0;padding:0;background:#edf0f4;color:var(--hd-accent,#76515e);text-align:center}
.hd-topic-body>.hd-panel{box-sizing:border-box}
.hd-dense>.hd-panel{box-sizing:border-box;background:color-mix(in srgb,currentColor 3%,white);margin:0;overflow:visible;text-align:left;line-height:1.22}
.hd-dense .hd-panel-title{font-size:1em;font-weight:700;margin:0 0 .3em;color:var(--hd-accent,#76515e);text-align:center}
.hd-dense .hd-panel-content{display:flow-root;min-width:0}
.hd-dense .hd-panel[data-resolved-flow=beside]>.hd-panel-content>.hd-panel-visual{float:left;width:53%!important;margin:0 4% 0 0!important}
.hd-dense .hd-panel[data-resolved-flow=beside]>.hd-panel-content>.hd-panel-description{margin-left:57%!important;width:43%!important}
.hd-dense .hd-panel[data-resolved-flow=gallery]>.hd-panel-content{display:grid;grid-template-columns:repeat(var(--hd-gallery-count),minmax(0,1fr));column-gap:4%}
.hd-dense .hd-panel[data-resolved-flow=gallery]>.hd-panel-content>*{grid-column:var(--hd-gallery-column);grid-row:var(--hd-gallery-row);min-width:0}
.hd-dense .hd-panel[data-resolved-flow=gallery]>.hd-panel-content>:nth-child(odd){text-align:center}
.hd-dense .hd-panel p,.hd-dense .hd-panel ul,.hd-dense .hd-panel ol{margin:.24em 0;font:inherit}
.hd-dense .hd-panel li{margin:0;padding:0;font:inherit}
.hd-dense .hd-panel ul,.hd-dense .hd-panel ol{padding-left:1.35em}
.hd-dense .hd-panel h4,.hd-dense .hd-panel h5{font:inherit;font-weight:bold;margin:.25em 0}
.hd-dense .hd-panel figure,.hd-dense .hd-panel .hd-figure,.hd-dense .hd-panel .hd-table,.hd-dense .hd-panel .hd-controlled-table{width:100%!important;margin:0!important;padding:0}
.hd-dense .hd-panel img{display:block;width:100%!important;height:auto!important;max-height:var(--hd-image-height,none)!important;object-fit:contain;object-position:center;margin:0 auto!important}
.hd-dense .hd-panel figcaption,.hd-dense .hd-panel .hd-table-caption{font:inherit;font-weight:bold;line-height:1.22;margin:.2em 0!important;text-align:center}
.hd-dense .hd-panel table{display:table;width:100%!important;table-layout:fixed;border-collapse:collapse;margin:0!important;font:inherit}
.hd-dense .hd-panel th,.hd-dense .hd-panel td{min-width:0!important;padding:.18em .24em!important;font:inherit;overflow-wrap:anywhere;border:1px solid #aaa}
.hd-dense .hd-panel th{font-weight:bold;background:#eee}
.hd-dense .hd-panel .katex-display{margin:.3em 0!important}
.hd-dense-error{background:#fff0ed;color:#a42018;border:1px solid;padding:10px;font:14px/1.4 sans-serif}
.marpit section:has(.hd-dense-error){overflow:auto;display:block}
.hd-dense:not([data-dense-status=ready])>.hd-panel{margin-bottom:8px}
`;

export function growDensePlan(plan:DensePlan,layers:DensePanelMeasure[][],level:number,width:number,height:number,gap:number):DensePlan {
  const base=plan.placements.map(p=>({...p,level})).sort((a,b)=>a.y-b.y||a.x-b.x);let positions=base.map(p=>({...p}));const unit=(width+gap)/12;
  const area=(p:typeof positions[number],lev:number,flow=p.flow)=>layers[lev]![p.index]!.areas?.[String(Math.round((p.width+gap)/unit))]?.[flow]??0;
  for(let iteration=0;iteration<168;iteration++){
    let best:typeof positions|undefined,bestGain=-Infinity;
    for(let i=0;i<positions.length;i++){
      const p=positions[i]!;if(layers[0]![p.index]!.kind!=='visual')continue;
      const col=String(Math.round((p.width+gap)/unit));
      for(let lev=0;lev<=p.level;lev++)for(const [flow,h] of Object.entries(layers[lev]![p.index]!.sizes[col]??{})){
        if(!Number.isFinite(h))continue;
        const gain=area(p,lev,flow)-area(p,p.level);if(gain<.01)continue;
        const trial=positions.map(q=>({...q}));Object.assign(trial[i]!,{height:h,level:lev,flow});
        trial.forEach((q,j)=>{q.y=Math.max(base[j]!.y,...trial.slice(0,j).filter(a=>Math.min(a.x+a.width,q.x+q.width)>Math.max(a.x,q.x)+.001).map(a=>a.y+a.height+gap));});
        if(Math.max(...trial.map(q=>q.y+q.height))>height+.001)continue;
        const score=gain/(Math.max(0,h-p.height)+1);
        if(score>bestGain){bestGain=score;best=trial;}
      }
    }
    if(!best)break;positions=best;
  }
  return {...plan,placements:positions,height:Math.max(...positions.map(p=>p.y+p.height))};
}
