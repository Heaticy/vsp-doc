import { parseHypoDoc, type DirectiveNode, type HypoDocNode } from '@hypodoc/parser-core';

/** H4 owns a theme region; H5 owns a panel. Content never changes owners. */
export function normalizeDense(node: DirectiveNode): DirectiveNode {
  const make=(name:string,anchor:HypoDocNode,title:string,children:HypoDocNode[]):DirectiveNode=>({
    type:'directive',name,id:`${name}:${anchor.id}`,sourceId:null,attributes:title?{title}:{},fenceLength:name==='topic'?6:5,
    position:{start:anchor.position.start,end:(children.at(-1)??anchor).position.end},children,
  });
  const panelize=(nodes:HypoDocNode[]):DirectiveNode[]=>{
    const result:DirectiveNode[]=[];let content:HypoDocNode[]=[],anchor:HypoDocNode|undefined,title='';
    const flush=()=>{if(anchor){if(!content.length)throw new Error(`Empty panel at line ${anchor.position.start.line}`);result.push(make('panel',anchor,title,content));}content=[];anchor=undefined;title='';};
    for(const n of nodes){
      if(n.type==='heading'&&n.depth===4)throw new Error('Nested H4 topics are not supported');
      if(n.type==='heading'&&n.depth===5){flush();anchor=n;title=n.text;}
      else if(n.type==='directive'&&n.name==='panel'){flush();if(!n.children.length)throw new Error('Empty panel');result.push(n);}
      else{anchor??=n;content.push(n);}
    }
    flush();if(!result.length)throw new Error('A topic must contain content');return result;
  };
  const hasHeadings=node.children.some(n=>n.type==='heading'&&n.depth===4);
  const hasTopics=node.children.some(n=>n.type==='directive'&&n.name==='topic');
  if(hasHeadings&&hasTopics)throw new Error('Use either H4 topics or explicit .topic blocks in a dense page');
  let topics:DirectiveNode[]=[];
  if(hasHeadings){
    let heading:HypoDocNode|undefined,body:HypoDocNode[]=[];
    const flush=()=>{if(heading){const t=make('topic',heading,heading.type==='heading'?heading.text:'',body);t.children=panelize(body);topics.push(t);}};
    for(const n of node.children){
      if(n.type==='heading'&&n.depth===4){flush();heading=n;body=[];}
      else{if(!heading)throw new Error('Place all dense content under an H4 topic');body.push(n);}
    }
    flush();
  }else if(hasTopics){
    if(node.children.some(n=>n.type!=='directive'||n.name!=='topic'))throw new Error('Do not mix topics and loose panels in one dense page');
    topics=node.children.map(n=>({...n,children:panelize((n as DirectiveNode).children)} as DirectiveNode));
  }else{
    if(node.attributes.columns!==undefined||node.attributes['column-weights']!==undefined)throw new Error('columns and column-weights require H4 topics or .topic blocks');
    if(!node.children.length||node.children.length>24||node.children.some(n=>n.type!=='directive'||n.name!=='panel'||!n.children.length))throw new Error('A dense page requires 1..24 nonempty panels or H4 topics');
    return node;
  }
  if(topics.length>8)throw new Error('A dense page supports at most 8 topics');
  if(topics.reduce((n,t)=>n+t.children.length,0)>24)throw new Error('A dense page supports at most 24 panels in total');
  return {...node,children:topics};
}

/** Expand heading shorthand without losing the original source line mapping. */
export function expandDenseHeadings(source:string):{text:string;lineMap:number[]} {
  const lines=source.replaceAll('\r\n','\n').split('\n');
  const parsed=parseHypoDoc(source);const nodes=parsed.nodes.filter((n):n is DirectiveNode=>n.type==='directive'&&n.name==='dense');
  const output:string[]=[],lineMap:number[]=[];let cursor=0;
  const add=(s:string,line:number)=>{output.push(s);lineMap.push(line);};
  const write=(node:HypoDocNode)=>{
    if(node.type==='directive'&&['dense','topic','panel'].includes(node.name)){
      const fence=':'.repeat(node.name==='dense'?7:node.name==='topic'?6:5);
      const attrs=Object.entries(node.attributes).map(([k,v])=>`${k}=${JSON.stringify(String(v))}`).join(' ');
      add(`${fence} {.${node.name}${node.sourceId?' #'+node.sourceId:''}${attrs?' '+attrs:''}}`,node.position.start.line);
      for(const child of node.children)write(child);
      add(fence,node.position.end.line);add('',node.position.end.line);
    }else for(let i=node.position.start.line-1;i<node.position.end.line;i++)add(lines[i]??'',i+1);
  };
  for(const node of nodes){
    while(cursor<node.position.start.line-1){add(lines[cursor]!,cursor+1);cursor++;}
    const normalized=normalizeDense(node);
    if(normalized===node){while(cursor<node.position.end.line){add(lines[cursor]!,cursor+1);cursor++;}}
    else{write(normalized);cursor=node.position.end.line;}
  }
  while(cursor<lines.length){add(lines[cursor]!,cursor+1);cursor++;}
  return {text:output.join('\n'),lineMap};
}

/** Hard outer constraints, independent of inner content optimization or seed. */
export function denseTopicRegions(count:number,width:number,height:number,gap:number,columns=0,weights:string='') {
  if(!Number.isInteger(count)||count<1||count>8)throw new Error('Dense topics must number 1..8');
  if(!Number.isInteger(columns)||columns<0||columns>4)throw new Error('columns must be 1..4, or omitted');
  const cols=columns|| (count<=3?count:count===4?2:3),rows=Math.ceil(count/cols);
  const ws=weights?weights.split(',').map(Number):Array(cols).fill(1) as number[];
  if(ws.length!==cols||ws.some(w=>!Number.isFinite(w)||w<=0||w>10))throw new Error('column-weights must provide one positive weight per column (max 10)');
  const usable=width-gap*(cols-1),rh=(height-gap*(rows-1))/rows;
  if(usable<=0||rh<=0)throw new Error('Topic regions have no usable area');
  const total=ws.reduce((a,b)=>a+b,0);const widths=ws.map(w=>usable*w/total);
  return Array.from({length:count},(_,i)=>({index:i,x:widths.slice(0,i%cols).reduce((a,b)=>a+b+gap,0),y:Math.floor(i/cols)*(rh+gap),width:widths[i%cols]!,height:rh}));
}
