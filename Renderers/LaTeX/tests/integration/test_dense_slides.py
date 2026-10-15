import json
import re
from pathlib import Path
import pytest
from hypolatex import starter
from hypolatex.convert import convert_markdown, ConversionError
from hypolatex.pdf_evidence import read_pdf_info, extract_text


def test_dense_starter_uses_real_measurements_and_preserves_content(runner,cli_app,tmp_path):
    source=starter.create(tmp_path/'dense.md','slides-dense')
    tex=source.with_suffix('.tex');convert_markdown(source,tex)
    text=tex.read_text();match=re.search(r'^%HYPO-DENSE-PLAN (.+)$',text,re.M)
    plans=json.loads(match[1]);assert len(plans)==1
    plan=plans[0]
    assert sorted(p['index'] for p in plan['placements'])==[0,1,2]
    assert len(plan['measurements'][0]['sizes'])==11
    assert all(p['height']>0 for p in plan['placements'])
    result=runner.invoke(cli_app,['build',str(source),'--strict','--json'])
    assert result.exit_code==0,result.output
    assert int(read_pdf_info(source.with_suffix('.pdf'))['pages'])==1
    content=extract_text(source.with_suffix('.pdf'))
    for word in ['当前结论','结果对照','下一步','数据采集','负责人']:
        assert word in content


@pytest.mark.parametrize('content,match',[
    (':::: {.dense fontsize="0"}\n::: {.panel}\nText\n:::\n::::','fontsize'),
    (':::: {.dense}\nText\n::::','only .panel'),
    (':::: {.dense}\n::: {.panel flow="beside"}\nText\n:::\n::::','exactly one'),
    (':::: {.dense}\n::: {.panel}\n```{=latex}\n\\input{/etc/passwd}\n```\n:::\n::::','raw content'),
    (':::: {.dense}\n::: {.panel}\n![Bad](../secret.png)\n:::\n::::','resource roots'),
    (':::: {.dense}\n::: {.panel}\nText\n:::\n::::\n\nUnbound text','exactly one .dense'),
])
def test_dense_rejects_invalid_or_unsafe_input_without_overwriting(tmp_path,content,match):
    source=tmp_path/'bad.md';source.write_text('---\nprofile: beamer\ntheme: simple\n---\n### Page\n'+content)
    output=source.with_suffix('.tex');output.write_text('previous output')
    with pytest.raises(ConversionError,match=match):convert_markdown(source,output)
    assert output.read_text()=='previous output'


def test_dense_convert_checks_source_relative_symlinks(tmp_path):
    outside=tmp_path/'outside';outside.mkdir();(outside/'secret.png').write_bytes(b'not a real picture')
    work=tmp_path/'work';work.mkdir();(work/'asset.png').symlink_to(outside/'secret.png')
    source=work/'image.md';source.write_text('---\nprofile: beamer\ntheme: simple\n---\n### Image\n:::: {.dense}\n::: {.panel}\n![](asset.png)\n:::\n::::\n')
    with pytest.raises(ConversionError,match='outside the allowed roots'):
        convert_markdown(source,source.with_suffix('.tex'))


def test_markdown_figure_caption_is_emitted_once(runner,cli_app,tmp_path):
    import struct,zlib
    def chunk(kind,data):
        return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',2,2,8,2,0,0,0))
    png+=chunk(b'IDAT',zlib.compress(b'\0'+b'\x55\x88\xaa'*2+b'\0'+b'\x55\x88\xaa'*2))+chunk(b'IEND',b'')
    (tmp_path/'image.png').write_bytes(png)
    source=tmp_path/'caption.md'
    source.write_text('''---
profile: beamer
theme: simple
title_page: false
---
### Caption
:::: {.dense}
::: {.panel title="Figure"}
![Unique figure caption](image.png)

Separate explanatory paragraph.
:::
::::
''')
    result=runner.invoke(cli_app,['build',str(source),'--strict','--json'])
    assert result.exit_code==0,result.output
    text=extract_text(source.with_suffix('.pdf'))
    assert text.count('Unique figure caption')==1
    assert 'Separate explanatory paragraph.' in text
