"""Browser acceptance for exported dense decks. Usage: python3 ... DIRECTORY"""
import json,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve();(root/'previews').mkdir(exist_ok=True)
report=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,channel='chromium')
    for name in ['auto','stack','rows']:
        page=browser.new_page(viewport={'width':1400,'height':1000})
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((root/f'{name}.html').as_uri())
        deadline=time.monotonic()+120
        while not all(el.get_attribute('data-dense-status') in ['ready','error'] for el in page.locator('.hd-dense').all()):
            assert time.monotonic()<deadline, 'dense layout did not complete'
            page.wait_for_timeout(100)
        status=page.locator('.hd-dense').evaluate_all("els=>els.map(e=>({status:e.dataset.denseStatus,error:e.querySelector('.hd-dense-error')?.textContent,panels:e.querySelectorAll(':scope>.hd-panel').length,images:e.querySelectorAll('img').length,flow:[...e.querySelectorAll(':scope>.hd-panel')].map(p=>p.dataset.resolvedFlow),plan:JSON.parse(e.dataset.layoutPlan||'null')}))")
        print(name,[(s['status'],s.get('error'),s['panels'],s['images']) for s in status])
        assert [s['status'] for s in status]==['ready']*3,status
        assert [s['panels'] for s in status]==[10,8,11]
        assert [s['images'] for s in status]==[9,6,9]
        assert not errors,errors
        failures=page.locator('.hd-panel').evaluate_all('''els=>els.flatMap(el=>{
          const r=el.getBoundingClientRect();
          return [...el.querySelectorAll('p,table,img,li,.hd-panel-title')].filter(c=>{const b=c.getBoundingClientRect();return b.right>r.right+2||b.bottom>r.bottom+2||b.left<r.left-2||b.top<r.top-2}).map(c=>({id:el.id,text:c.textContent.slice(0,70)}));
        })''')
        assert not failures,failures
        for i,n in enumerate([5,7,13]):page.locator('.marpit>svg').nth(i).screenshot(path=root/'previews'/f'browser-{name}-{n}.png')
        report.append({'name':name,'pages':status,'js_errors':errors,'overflow':failures})
        page.close()
    browser.close()
(root/'browser-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('All browser layouts preserve panels, images and text within their measured bounds.')
