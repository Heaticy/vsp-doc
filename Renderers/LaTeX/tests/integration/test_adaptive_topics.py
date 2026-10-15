import json,re
import pytest
from hypolatex.convert import convert_markdown,ConversionError


def test_formula_width_drives_outer_span_and_order_dependencies(tmp_path):
    formula=r'\underbrace{'+ '+'.join(['a']*32)+r'}_{\text{wide}}'
    source=tmp_path/'adaptive.md'
    source.write_text('''---
profile: beamer
theme: simple
title_page: false
---
### Formula driven allocation
::::::: {.dense fontsize="7"}
:::::: {.topic #inputs title="Inputs"}
Simple inputs.
::::::
:::::: {.topic #conditions title="Conditions"}
Simple conditions.
::::::
:::::: {.topic #formula title="Wide formula" after="inputs,conditions,notes"}
$$'''+formula+'''$$
::::::
:::::: {.topic #notes title="Notes"}
Notes before the final expression.
::::::
:::::::
''')
    output=source.with_suffix('.tex');convert_markdown(source,output)
    plan=json.loads(re.search(r'^%HYPO-DENSE-PLAN (.+)$',output.read_text(),re.M)[1])[0]
    eq=next(t for t in plan['topics'] if t['id']=='formula')
    assert eq['rect']['width']>300
    assert plan['reading_order'].index(2)>plan['reading_order'].index(3)
    assert eq['body']['width']>=eq['plan']['formulas'][0]['width']
    previous=output.read_bytes()
    source.write_text(source.read_text().replace('fontsize="7"','fontsize="7" columns="2"'))
    with pytest.raises(ConversionError,match='conflicts'):convert_markdown(source,output)
    assert output.read_bytes()==previous


def test_dependency_cycle_is_rejected_before_measurement(tmp_path):
    source=tmp_path/'cycle.md';source.write_text('''---
profile: beamer
theme: simple
---
### Cycle
::::::: {.dense}
:::::: {.topic #a title="A" after="b"}
Text.
::::::
:::::: {.topic #b title="B" after="a"}
Text.
::::::
:::::::
''')
    with pytest.raises(ConversionError,match='cycle'):convert_markdown(source,source.with_suffix('.tex'))
