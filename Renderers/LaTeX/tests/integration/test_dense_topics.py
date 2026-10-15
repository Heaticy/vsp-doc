import json,re
import pytest
from hypolatex.convert import convert_markdown,ConversionError

SOURCE='''---
profile: beamer
theme: simple
title_page: false
font_preset: portable
---
### Topics
:::: {.dense columns="2"}
#### Power
##### Formula
Inline $P=CV^2f$ and description.
#### Fraction
##### Display
$$\\eta=\\frac{a_1+a_2}{b^2}$$
#### Matrix
$$A=\\begin{bmatrix}1&2\\\\3&4\\end{bmatrix}$$
#### Notes
Independent topic text.
::::
'''

def test_h4_regions_h5_panels_and_natural_math_boxes(tmp_path):
    src=tmp_path/'topics.md';src.write_text(SOURCE);out=src.with_suffix('.tex');convert_markdown(src,out)
    plan=json.loads(re.search(r'^%HYPO-DENSE-PLAN (.+)$',out.read_text(),re.M)[1])[0]
    assert plan['family']=='topics';assert [t['title'] for t in plan['topics']]==['Power','Fraction','Matrix','Notes']
    topics=plan['topics'];assert topics[0]['rect']['x']==topics[2]['rect']['x'];assert topics[0]['rect']['height']==topics[3]['rect']['height']
    for t in topics:
        body=t['body'];assert body['x']>=t['rect']['x'];assert body['y']>=t['rect']['y']
        for p in t['plan']['placements']:
            assert p['x']+p['width']<=body['width']+.001
            assert p['y']+p['height']<=body['height']+.001
    math=[f for t in topics for f in t['plan']['formulas']]
    assert len(math)==3
    assert all(m['width']>0 and m['height']>0 and m['depth']>=0 for m in math)
    assert math[1]['height']+math[1]['depth']>math[0]['height']+math[0]['depth']


def test_wide_formula_cannot_escape_its_topic(tmp_path):
    equation=r'\underbrace{'+ '+'.join(['a']*32)+r'}_{\text{wide}}'
    text='---\nprofile: beamer\ntheme: simple\ntitle_page: false\n---\n### Page\n:::: {.dense columns="2"}\n#### Wide\n$$'+equation+'$$\n#### Other\nText\n::::'
    src=tmp_path/'wide.md';src.write_text(text);out=src.with_suffix('.tex');out.write_text('previous output')
    with pytest.raises(ConversionError,match="topic 'Wide'"):convert_markdown(src,out)
    assert out.read_text()=='previous output'
    src.write_text(text.replace('columns="2"','columns="1"'));convert_markdown(src,out)
    assert 'HYPO-DENSE-PLAN' in out.read_text()
