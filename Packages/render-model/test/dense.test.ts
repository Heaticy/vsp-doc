import {describe,it,expect} from 'vitest';
import {solveDenseLayout,type DensePanelMeasure} from '../src/dense';
const fixture=():DensePanelMeasure[]=>Array.from({length:6},(_,i)=>({kind:i%2===0?'visual':'text',weight:1,sizes:Object.fromEntries(Array.from({length:11},(_,j)=>{const col=j+2,w=404*col/12-4;return [String(col),i%2===0?{stack:w/(1.4+i*.2)+18,beside:Math.max(w*.53/(1.4+i*.2),Math.ceil(200/(w*.43))*8)+12}:{stack:Math.ceil(450/w)*9+8}]}))}));
describe('measured dense layout',()=>{
  it.each(['auto','rows','columns','mosaic'])('%s preserves every panel within bounds without overlap',family=>{
    const plan=solveDenseLayout(fixture(),400,170,4,family);
    expect(plan.placements.map(p=>p.index).sort()).toEqual([0,1,2,3,4,5]);
    for(const [i,p] of plan.placements.entries()){
      expect(p.x+p.width).toBeLessThanOrEqual(400.001);expect(p.y+p.height).toBeLessThanOrEqual(170.001);
      for(const q of plan.placements.slice(i+1))expect(Math.min(p.x+p.width,q.x+q.width)-Math.max(p.x,q.x)<.01||Math.min(p.y+p.height,q.y+q.height)-Math.max(p.y,q.y)<.01).toBe(true);
    }
    expect(solveDenseLayout(fixture(),400,170,4,family)).toEqual(plan);
  });
  it('fails without dropping a panel or reducing font size',()=>{const p=fixture();p[2]!.sizes={};expect(()=>solveDenseLayout(p,400,170,4)).toThrow(/No dense layout fits/);});
});

it('selects a text-only layout even with negative whitespace scores',()=>{
 expect(solveDenseLayout([{sizes:{'2':{stack:30},'12':{stack:20}},kind:'text'}],400,50,4).placements).toHaveLength(1);
});
