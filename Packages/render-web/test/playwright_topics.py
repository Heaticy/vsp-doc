"""Desktop renderer regression: topic ownership, edits and display-math height.

python3 Packages/render-web/test/playwright_topics.py reports/dense-topics-review-2026-10-04
"""
from pathlib import Path
import base64,json,subprocess,sys,tempfile,time
from playwright.sync_api import sync_playwright
repo=Path(__file__).resolve().parents[3];root=Path(sys.argv[1]).resolve()
resources={str(p.relative_to(root)):'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode() for p in (root/'assets').glob('*.png')}
with tempfile.TemporaryDirectory(prefix='hypodoc-topics-browser-') as work:
    work=Path(work)
    subprocess.run(['pnpm','--filter','hypodoc-vscode','exec','esbuild','../../Packages/render-web/test/dense-harness.tsx','--bundle','--platform=browser','--format=iife',f'--outfile={work}/harness.js','--loader:.woff=file','--loader:.woff2=file','--loader:.ttf=file','--loader:.png=file'],cwd=repo,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    (work/'index.html').write_text('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="harness.css"><div id="root"></div><script src="harness.js"></script>')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,channel='chromium');page=browser.new_page(viewport={'width':1400,'height':1000})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto((work/'index.html').as_uri());page.evaluate('(r)=>window.denseResources=r',resources)
        adaptive=(root/'adaptive.md').exists()
        original=(root/('adaptive.md' if adaptive else 'hierarchy.md')).read_text()
        sources=[original,original.replace('总体性能','总体性能与进展')]
        if adaptive:sources.extend([(root/'fixed.md').read_text(),original])
        if (root/'formulas.md').exists():sources.append((root/'formulas.md').read_text())
        for source in sources:
            page.evaluate('(s)=>window.showDense(s)',source);page.wait_for_selector('.hd-topic');deadline=time.monotonic()+40
            while not all(e.get_attribute('data-dense-status') in ['ready','error'] for e in page.locator('.hd-dense').all()):
                assert time.monotonic()<deadline;page.wait_for_timeout(100)
            states=page.locator('.hd-dense').evaluate_all('es=>es.map(e=>({status:e.dataset.denseStatus,error:e.querySelector(".hd-dense-error")?.textContent}))')
            assert all(s['status']=='ready' for s in states),states
            if '公式尺寸验证' in source:assert page.locator('.katex').count()==4
            else:assert page.locator('.hd-topic').count()==12 and page.locator('.hd-topic img').count()==24
            assert page.locator('.hd-topic').evaluate_all('''ts=>ts.every(t=>{
              const r=t.getBoundingClientRect();return [...t.querySelectorAll('.hd-panel,p,img,table,.katex-display')].every(e=>{const b=e.getBoundingClientRect();return b.width===0||(b.left>=r.left-2&&b.right<=r.right+2&&b.top>=r.top-2&&b.bottom<=r.bottom+2)})
            })''')
        assert not errors,errors;browser.close()
(root/'desktop-validation.json').write_text(json.dumps({'topics':12,'pictures':24,'formulas':4 if (root/'formulas.md').exists() else 0,'adaptive_to_fixed_to_adaptive':adaptive,'rerender_errors':errors,'status':'passed'},indent=2))
print('Desktop hierarchy, edits and formulas passed.')
