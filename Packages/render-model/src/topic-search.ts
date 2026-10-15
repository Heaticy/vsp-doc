export interface TopicRect {index:number;x:number;y:number;width:number;height:number}
export interface TopicCandidate {regions:TopicRect[];family:string;order:number[]}

/** Bounded ordered cuts; only a final spanning band may move a peer by default. */
export function denseTopicCandidates(count:number,width:number,height:number,gap:number,order='auto',after:number[][]=Array.from({length:count},()=>[])):TopicCandidate[] {
  if(!Number.isInteger(count)||count<1||count>8||![width,height,gap].every(Number.isFinite)||Math.min(width,height)<=0||gap<0)throw new Error('Outer layout requires 1..8 topics and a positive canvas');
  if(after.length!==count||after.some(refs=>refs.some(j=>!Number.isInteger(j)||j<0||j>=count)))throw new Error('Invalid topic dependency index');
  if(!['auto','source'].includes(order))throw new Error('topic-order must be auto or source');
  const remaining=Array.from({length:count},(_,i)=>i),topological:number[]=[];
  while(remaining.length){const ready=remaining.find(i=>after[i]!.every(j=>topological.includes(j)));if(ready===undefined)throw new Error('Topic dependencies contain a cycle');remaining.splice(remaining.indexOf(ready),1);topological.push(ready);}
  const valid=(seq:number[])=>after.every((refs,i)=>refs.every(j=>seq.indexOf(j)<seq.indexOf(i)));
  const source=Array.from({length:count},(_,i)=>i);
  if(order==='source'&&!valid(source))throw new Error('Source topic order conflicts with after dependencies');
  const base=order==='source'?source:topological,orders=[base];
  if(order==='auto')for(const topic of base.slice(1)){const seq=[...base.filter(i=>i!==topic),topic];if(valid(seq)&&!orders.some(o=>o.join(',')===seq.join(',')))orders.push(seq);}
  const result:TopicCandidate[]=[],seen=new Set<string>();
  const add=(regions:TopicRect[],family:string,seq:number[])=>{const key=JSON.stringify(regions.map(r=>[r.index,...[r.x,r.y,r.width,r.height].map(v=>Math.round(v*1e5)/1e5)]));if(!seen.has(key)){seen.add(key);result.push({regions,family,order:seq});}};
  const proportions=(n:number)=>n===1?[[1]]:n===2?[[1,1],[1,2],[2,1],[2,3],[3,2]]:n===3?[[1,1,1],[1,2,2],[2,1,2],[2,2,1]]:[[1,1,1,1]];
  if(count===1)return [{regions:[{index:0,x:0,y:0,width,height}],family:'single',order:[0]}];
  for(const seq of orders){
    if(count<=4&&seq===base)for(const ws of proportions(count)){
      let x=0;const regions:TopicRect[]=[];const total=ws.reduce((a,b)=>a+b,0);
      seq.forEach((index,j)=>{const w=(width-gap*(count-1))*ws[j]!/total;regions.push({index,x,y:0,width:w,height});x+=w+gap;});add(regions,`row-${count}`,seq);
    }
    for(let first=Math.max(1,count-4);first<=Math.min(4,count-1);first++){
      const second=count-first;if(seq!==base&&second!==1)continue;
      for(const fraction of [.25,.35,.45,.5,.55,.65,.75])for(const a of proportions(first))for(const b of proportions(second)){
        const h1=(height-gap)*fraction,h2=height-gap-h1,regions:TopicRect[]=[];
        for(const [ids,ws,y,h] of [[seq.slice(0,first),a,0,h1],[seq.slice(first),b,h1+gap,h2]] as [number[],number[],number,number][]){
          let x=0;const total=ws.reduce((a,b)=>a+b,0);
          ids.forEach((index,j)=>{const w=(width-gap*(ids.length-1))*ws[j]!/total;regions.push({index,x,y,width:w,height:h});x+=w+gap;});
        }
        add(regions,`rows-${first}-${second}`,seq);
      }
    }
  }
  if(count>=3)for(let a=1;a<=Math.min(4,count-2);a++)for(let b=1;b<=Math.min(4,count-a-1);b++){
    const c=count-a-b;if(c<1||c>4)continue;
    for(const hs of [[1,1,1],[1,2,1],[2,1,1],[1,1,2]]){
      const regions:TopicRect[]=[];let offset=0,y=0;const total=hs.reduce((x,z)=>x+z,0);
      [a,b,c].forEach((n,k)=>{const h=(height-2*gap)*hs[k]!/total,w=(width-gap*(n-1))/n;for(let j=0;j<n;j++)regions.push({index:base[offset+j]!,x:j*(w+gap),y,width:w,height:h});y+=h+gap;offset+=n;});
      add(regions,`rows-${a}-${b}-${c}`,base);
    }
  }
  for(const hs of [Array(count).fill(1),...base.map((_,j)=>base.map((__,i)=>i===j?2:1))]){
    const regions:TopicRect[]=[];let y=0;const total=hs.reduce((a,b)=>a+b,0);
    base.forEach((index,j)=>{const h=(height-gap*(count-1))*hs[j]!/total;regions.push({index,x:0,y,width,height:h});y+=h+gap;});add(regions,'stacked-topics',base);
  }
  if(count>=3)for(const fraction of [.33,.4,.5,.6,.67]){
    const w=(width-gap)*fraction,rh=(height-gap*(count-2))/(count-1);
    const regions=[{index:base[0]!,x:0,y:0,width:w,height},...base.slice(1).map((index,j)=>({index,x:w+gap,y:j*(rh+gap),width:width-gap-w,height:rh}))];add(regions,'lead-column',base);
  }
  if(count===4)for(const fraction of [.25,.33,.4]){
    const left=(width-gap)*fraction,right=width-gap-left,x=left+gap;
    for(const vertical of [.4,.5,.6])for(const ws of proportions(2)){
      const top=(height-gap)*vertical,bottom=height-gap-top,a=(right-gap)*ws[0]!/(ws[0]!+ws[1]!),b=right-gap-a;
      add([{index:base[0]!,x:0,y:0,width:left,height},
        {index:base[1]!,x,y:0,width:a,height:top},
        {index:base[2]!,x:x+a+gap,y:0,width:b,height:top},
        {index:base[3]!,x,y:top+gap,width:right,height:bottom}],'lead-with-split',base);
    }
  }
  return result;
}

export function denseTopicScore(candidate:TopicCandidate,results:{ink:number;aspect:number;images?:{area:number;weight:number}[]}[],width:number,height:number):number {
  let utility=0,waste=0,widthLoss=0;
  candidate.regions.forEach((rect,i)=>{const info=results[i]!,ink=Math.max(1,info.ink);utility+=Math.log(ink);waste+=(1-Math.min(1,ink/(rect.width*rect.height)))**2;const preferred=Math.min(width,height*.42*Math.max(1,info.aspect));widthLoss+=Math.max(0,1-rect.width/preferred)**2;});
  const inversions=candidate.order.reduce((sum,a,i)=>sum+candidate.order.slice(i+1).filter(b=>a>b).length,0);
  const images=results.flatMap(r=>r.images??[]).filter(im=>im.area>0),sizes=images.map(im=>im.area).sort((a,b)=>a-b);
  let starvation=0;if(sizes.length){const middle=(sizes[Math.floor((sizes.length-1)/2)]!+sizes[Math.floor(sizes.length/2)]!)/2;starvation=images.reduce((s,im)=>s+Math.max(0,1-im.area/(middle*.5))**2*im.weight,0);}
  return utility-.35*waste-4.0*widthLoss-.04*inversions-.8*starvation;
}
