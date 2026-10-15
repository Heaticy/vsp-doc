import {it,expect} from 'vitest';
import {parseHypoDoc} from '@hypodoc/parser-core';
import {normalizeDense,expandDenseHeadings,denseTopicRegions} from '../src/dense-topics';
const source='---\nprofile: beamer\n---\n### Page\n:::: {.dense columns="2"}\n#### A\nIntro A\n##### A1\nBody A1\n#### B\n##### B1\nBody B1\n::::';
it('keeps H4 ownership and H5 panels, including introductory text',()=>{
 const parsed=parseHypoDoc(source),node=parsed.nodes.find(n=>n.type==='directive')!;
 if(node.type!=='directive')throw Error();const dense=normalizeDense(node);
 expect(dense.children.map(n=>n.type==='directive'&&n.attributes.title)).toEqual(['A','B']);
 expect(dense.children.map(n=>n.type==='directive'&&n.children.length)).toEqual([2,1]);
 expect(JSON.stringify(dense.children[0])).not.toContain('Body B1');
 const expanded=expandDenseHeadings(source);expect(parseHypoDoc(expanded.text).valid).toBe(true);
 expect(expanded.lineMap[expanded.text.split('\n').indexOf('Body B1')]).toBe(12);
});
it('rejects orphan content and empty topics rather than mixing membership',()=>{
 const wrap=(body:string)=>parseHypoDoc(':::: {.dense}\n'+body+'\n::::').nodes[0]!;
 for(const body of ['Orphan\n#### A\nText','#### A\n#### B\nText']){const n=wrap(body);if(n.type==='directive')expect(()=>normalizeDense(n)).toThrow();}
});
it('four themes have stable aligned rectangles and explicit width ratios',()=>{
 const equal=denseTopicRegions(4,400,200,10,2);expect(equal.map(r=>[r.x,r.y,r.width,r.height])).toEqual([[0,0,195,95],[205,0,195,95],[0,105,195,95],[205,105,195,95]]);
 const weighted=denseTopicRegions(4,400,200,10,2,'3,2');expect(weighted[0]!.width/weighted[1]!.width).toBe(1.5);
 expect(()=>denseTopicRegions(4,400,200,10,2,'3')).toThrow();
});
