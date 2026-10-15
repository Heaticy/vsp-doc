import pytest
from hypolatex.topic_search import candidates, score
from hypolatex.dense_layout import DenseLayoutError


def test_adaptive_outer_candidates_have_variable_topology_widths_and_heights():
    layouts=candidates(4,400,180,4)
    assert {'rows-3-1','rows-2-2','rows-1-3','lead-column','lead-with-split','rows-2-1-1'} <= {c['family'] for c in layouts}
    assert any(c['order']==[0,1,3,2] and c['family']=='rows-3-1' for c in layouts)
    assert any(c['regions'][0]['width']!=c['regions'][1]['width'] for c in layouts)
    for c in layouts:
        assert sorted(r['index'] for r in c['regions'])==list(range(4))
        for i,r in enumerate(c['regions']):
            assert r['x']>=0 and r['y']>=0 and r['x']+r['width']<=400.001 and r['y']+r['height']<=180.001
            for q in c['regions'][i+1:]:
                assert min(r['x']+r['width'],q['x']+q['width'])-max(r['x'],q['x'])<.001 or min(r['y']+r['height'],q['y']+q['height'])-max(r['y'],q['y'])<.001


def test_source_order_and_explicit_dependencies_are_hard_constraints():
    assert all(c['order']==[0,1,2,3] for c in candidates(4,400,180,4,'source'))
    after=[[],[],[1,3],[]]
    assert all(c['order'].index(2)>c['order'].index(3) for c in candidates(4,400,180,4,after=after))
    with pytest.raises(DenseLayoutError,match='cycle'):candidates(2,400,180,4,after=[[1],[0]])


def test_image_area_balance_is_a_soft_preference():
    candidate=candidates(1,400,180,4)[0]
    def rate(areas):
        return score(candidate,[dict(ink=30000,aspect=1,images=[dict(area=a,weight=1) for a in areas])],400,180)
    assert rate([100,100,100])>rate([1,100,199])
    assert rate([1,1,1])==rate([100,100,100])  # No absolute image-size floor.
