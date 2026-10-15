"""Hard topic ownership and formula bounds in the exported browser runtime."""
from pathlib import Path
import json,sys,time
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve();pre=root/'previews';pre.mkdir(exist_ok=True);results=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,channel='chromium')
 for name in ['hierarchy','formulas','flat']:
  page=browser.new_page(viewport={'width':1500,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((root/f'{name}.html').as_uri());deadline=time.monotonic()+90
  while not all(e.get_attribute('data-dense-status') in ['ready','error'] for e in page.locator('.hd-dense').all()):
   assert time.monotonic()<deadline;page.wait_for_timeout(100)
  status=page.locator('.hd-dense').evaluate_all('es=>es.map(e=>({status:e.dataset.denseStatus,error:e.querySelector(".hd-dense-error")?.textContent}))')
  assert all(s['status']=='ready' for s in status),status
  assert not errors,errors
  bounds=page.locator('.hd-topic').evaluate_all('''topics=>topics.map(t=>{
   const outer=t.getBoundingClientRect();
   const bad=[...t.querySelectorAll('.hd-panel,p,img,table,.katex-display,.hd-topic-title')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.left<outer.left-1.5||r.right>outer.right+1.5||r.top<outer.top-1.5||r.bottom>outer.bottom+1.5)}).map(e=>e.className||e.tagName);
   return {title:t.querySelector('.hd-topic-title').textContent,rect:[outer.x,outer.y,outer.width,outer.height],images:t.querySelectorAll('img').length,panels:t.querySelectorAll('.hd-panel').length,bad,formulas:JSON.parse(t.querySelector('.hd-topic-body').dataset.formulaMetrics||'[]')};
  })''')
  assert all(not b['bad'] for b in bounds),bounds
  if name!='flat':assert len(bounds)==(4 if name=='formulas' else 12)
  if name=='hierarchy':
   assert sum(b['images'] for b in bounds)==24
   for i in range(0,12,4):
    r=[b['rect'] for b in bounds[i:i+4]];assert abs(r[0][0]-r[2][0])<1 and abs(r[0][1]-r[1][1])<1 and abs(r[0][3]-r[3][3])<1
  for i,svg in enumerate(page.locator('.marpit>svg').all()):svg.screenshot(path=pre/f'browser-{name}-{i+1}.png')
  results.append({'name':name,'topics':bounds,'errors':errors});page.close()
 for name,expected in [('wide','error'),('wide-fixed','ready')]:
  page=browser.new_page();page.goto((root/f'{name}.html').as_uri());page.wait_for_selector('.hd-dense');deadline=time.monotonic()+30
  while page.locator('.hd-dense').first.get_attribute('data-dense-status') not in ['ready','error']:
   assert time.monotonic()<deadline;page.wait_for_timeout(100)
  status=page.locator('.hd-dense').first.get_attribute('data-dense-status')
  assert status==expected,(name,status,page.locator('.hd-dense').first.inner_text()[:300])
  results.append({'name':name,'status':status});page.close()
 browser.close()
(root/'browser-validation.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print('Browser topic boundaries and formula checks passed.')
