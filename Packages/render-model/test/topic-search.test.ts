import {it,expect} from 'vitest';
import {denseTopicCandidates,denseTopicScore} from '../src/topic-search';
it('searches variable outer cuts while keeping complete disjoint topics',()=>{
 const cs=denseTopicCandidates(4,400,180,4);expect(cs.some(c=>c.family==='rows-3-1'&&c.order.join(',')==='0,1,3,2')).toBe(true);
 for(const c of cs){expect(c.regions.map(r=>r.index).sort()).toEqual([0,1,2,3]);for(const [i,r] of c.regions.entries()){expect(r.x+r.width).toBeLessThanOrEqual(400.001);expect(r.y+r.height).toBeLessThanOrEqual(180.001);for(const q of c.regions.slice(i+1))expect(Math.min(r.x+r.width,q.x+q.width)-Math.max(r.x,q.x)<.001||Math.min(r.y+r.height,q.y+q.height)-Math.max(r.y,q.y)<.001).toBe(true);}}
});
it('prefers balanced image areas without an absolute size floor',()=>{
 const candidate=denseTopicCandidates(1,400,180,4)[0]!;
 const rate=(areas:number[])=>denseTopicScore(candidate,[{ink:30000,aspect:1,images:areas.map(area=>({area,weight:1}))}],400,180);
 expect(rate([100,100,100])).toBeGreaterThan(rate([1,100,199]));
 expect(rate([1,1,1])).toBe(rate([100,100,100]));
});
it('respects source order and dependency edges',()=>{
 expect(denseTopicCandidates(4,400,180,4,'source').every(c=>c.order.join(',')==='0,1,2,3')).toBe(true);
 expect(denseTopicCandidates(4,400,180,4,'auto',[[],[],[1,3],[]]).every(c=>c.order.indexOf(2)>c.order.indexOf(3))).toBe(true);
 expect(()=>denseTopicCandidates(2,400,180,4,'auto',[[1],[0]])).toThrow(/cycle/);
});
