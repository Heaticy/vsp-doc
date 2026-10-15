import math
import pytest
from hypolatex.dense_layout import solve, DenseLayoutError


def fixture():
    panels=[]
    for i in range(6):
        sizes={}
        for col in range(2,13):
            w=(400+4)*col/12-4
            sizes[str(col)]={'stack':(w/(1.4+i*.2)+18 if i%2==0 else math.ceil(450/w)*9+8)}
            if i%2==0:sizes[str(col)]['beside']=max(w*.53/(1.4+i*.2),math.ceil(200/(w*.43))*8)+12
        panels.append({'sizes':sizes,'kind':'visual' if i%2==0 else 'text','weight':1})
    return panels


@pytest.mark.parametrize('family',['auto','rows','columns','mosaic'])
def test_measured_panels_are_complete_disjoint_and_inside_page(family):
    plan=solve(fixture(),400,170,4,family)
    assert sorted(p['index'] for p in plan['placements'])==list(range(6))
    for i,p in enumerate(plan['placements']):
        assert 0<=p['x']<=400-p['width']+.001
        assert 0<=p['y']<=170-p['height']+.001
        for q in plan['placements'][i+1:]:
            assert min(p['x']+p['width'],q['x']+q['width'])-max(p['x'],q['x'])<.01 or min(p['y']+p['height'],q['y']+q['height'])-max(p['y'],q['y'])<.01
    assert plan==solve(fixture(),400,170,4,family)


def test_measurement_failure_does_not_silently_drop_content():
    panels=fixture();panels[1]['sizes']={}
    with pytest.raises(DenseLayoutError,match='No dense layout fits'):
        solve(panels,400,170,4)


def test_large_text_does_not_silently_shrink_font():
    panels=[{'sizes':{str(c):{'stack':1000} for c in range(2,13)},'kind':'text'}]
    with pytest.raises(DenseLayoutError,match='No dense layout fits'):
        solve(panels,400,170,4)


def test_remaining_space_enlarges_images_without_overlaps():
    from hypolatex.dense_layout import grow
    small=[{'sizes':{'6':{'stack':30}},'areas':{'6':{'stack':1800}},'kind':'visual'} for _ in range(2)]
    large=[{'sizes':{'6':{'stack':70}},'areas':{'6':{'stack':5000}},'kind':'visual'} for _ in range(2)]
    plan={'family':'rows','score':0,'height':30,'placements':[{'index':i,'x':i*202,'y':0,'width':198,'height':30,'flow':'stack'} for i in range(2)]}
    result=grow(plan,[large,small],1,400,80,4)
    assert [p['height'] for p in result['placements']]==[70,70]
    assert result['height']==70


def test_text_only_negative_scores_still_choose_a_candidate():
    panels=[{'sizes':{'2':{'stack':30},'12':{'stack':20}},'kind':'text'}]
    assert len(solve(panels,400,50,4)['placements'])==1


def test_topic_regions_are_hard_aligned_constraints():
    from hypolatex.dense_layout import topic_regions
    regions=topic_regions(4,400,200,10,2)
    assert [(r['x'],r['y'],r['width'],r['height']) for r in regions]==[(0,0,195,95),(205,0,195,95),(0,105,195,95),(205,105,195,95)]
    weighted=topic_regions(4,400,200,10,2,'3,2')
    assert weighted[0]['width']/weighted[1]['width']==1.5
    with pytest.raises(DenseLayoutError):topic_regions(4,400,200,10,2,'3')
