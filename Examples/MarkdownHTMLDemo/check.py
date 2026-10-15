"""Browser-level rendering assertions; no VS Code instance or plugin is involved."""
import argparse, json
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument('directory',type=Path)
parser.add_argument('--browser')
args=parser.parse_args();out=args.directory.resolve()
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,**({'executable_path':args.browser} if args.browser else {}))
    reports={}
    for theme in ['default','school']:
        html=out/f'Demo-{theme}.html'
        if not html.exists():continue
        page=browser.new_page(viewport={'width':1280,'height':900})
        errors=[];requests=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http://','https://')) else None)
        page.goto(html.as_uri(),wait_until='networkidle')
        page.evaluate('document.fonts.ready')
        page.evaluate('async()=>Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))')
        stats=page.evaluate('''()=>[...document.querySelectorAll('section')].map((s,i)=>{
          const r=s.getBoundingClientRect(),c=getComputedStyle(s),width=r.width-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight);
          const info=e=>{if(!e)return null;const a=getComputedStyle(e),b=e.getBoundingClientRect();return {width:b.width,height:b.height,fontSize:parseFloat(a.fontSize),weight:a.fontWeight,padding:a.padding,align:a.textAlign}};
          const tb=s.querySelector('table')?.getBoundingClientRect();
          const img=s.querySelector('p > img')?.getBoundingClientRect();
          return {page:i+1,contentWidth:width,heading:s.querySelector('h1,h2')?.textContent,table:info(s.querySelector('table')),tableCenterDelta:tb ? Math.abs(tb.x+tb.width/2-r.x-r.width/2):null,rows:[...s.querySelectorAll('tr')].map(e=>({width:e.getBoundingClientRect().width,cellWidths:[...e.querySelectorAll('th,td')].map(c=>c.getBoundingClientRect().width)})),cells:[...s.querySelectorAll('th,td')].map(info),
            inlineImage:img ? {width:img.width,centerDelta:Math.abs(img.x+img.width/2-r.x-r.width/2)}:null,
            blocks:[...s.querySelectorAll('.hd-callout')].map(e=>({kind:e.dataset.hypodocKind,id:e.id,title:info(e.querySelector('strong')),body:info(e.querySelector('p'))})),
            figure:info(s.querySelector('figure')),image:info(s.querySelector('figure img')),caption:s.querySelector('figcaption')?.textContent,
            paragraphAlign:getComputedStyle(s).textAlign,
            broken:[...s.querySelectorAll('img')].filter(e=>!e.complete||!e.naturalWidth).length,
            overflow:[...s.querySelectorAll('h1,h2,p,li,pre,table,figure')].filter(e=>{const b=e.getBoundingClientRect();return b.width&&b.height&&(b.right>r.right+2||b.left<r.left-2||b.bottom>r.bottom+2||b.top<r.top-2)}).map(e=>e.tagName)};
        })''')
        assert len(stats)==7
        assert not errors and not requests,(errors,requests)
        for row in stats:
            assert row['broken']==0
            assert row['paragraphAlign']=='left'
            assert not row['overflow'],(theme,row)
            if row['table']:
                assert abs(row['table']['width']/row['contentWidth']-.8)<.003,row
                assert all(c['padding']=='7px 12px' for c in row['cells']),row
                assert row['tableCenterDelta']<1,row
                assert all(abs(r['width']-row['table']['width'])<3 and abs(sum(r['cellWidths'])-row['table']['width'])<3 for r in row['rows']),row
            if row['inlineImage']:
                assert row['inlineImage']['centerDelta']<1,row
                assert abs(row['inlineImage']['width']/row['contentWidth']-.75)<.003,row
            for block in row['blocks']:
                assert abs(block['title']['fontSize']/block['body']['fontSize']-.9)<.001,block
                assert block['title']['weight']=='600',block
                assert block['kind'] in ['warning','task'] and block['id']
            if row['figure']:
                assert abs(row['figure']['width']/row['contentWidth']-.6)<.003,row
                assert abs(row['image']['width']-row['figure']['width'])<1,row
                assert row['caption'].startswith('图 1：'),row
        assert not stats[0]['heading'].startswith('1.')
        assert stats[1]['heading'].startswith('1.')
        page.emulate_media(media='print')
        page.pdf(path=str(out/f'Demo-{theme}.pdf'),print_background=True,prefer_css_page_size=True)
        reports[theme]={'pages':stats,'requests':requests,'errors':errors}
        page.close()
    browser.close()
    (out/'browser-checks.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
    print('PASS:',', '.join(reports),'— theme, numbering, block fonts, image width, cell padding, overflow, offline resources')
