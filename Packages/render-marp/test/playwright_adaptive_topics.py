"""Actual-size outer search: ownership, nonuniform topology, no content loss."""
from pathlib import Path
import json,sys,time
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve();(root/'previews').mkdir(exist_ok=True);reports=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,channel='chromium')
 for name in ['adaptive','fixed']:
  page=browser.new_page(viewport={'width':1500,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));start=time.monotonic()
  page.goto((root/f'{name}.html').as_uri());page.wait_for_selector('.hd-dense');deadline=start+90
  while not all(e.get_attribute('data-dense-status') in ['ready','error'] for e in page.locator('.hd-dense').all()):
   assert time.monotonic()<deadline;page.wait_for_timeout(100)
  bad=page.locator('.hd-dense-error').all_text_contents();assert not bad,bad;assert not errors,errors
  info=page.locator('.hd-topic').evaluate_all('''ts=>ts.map(t=>{
   const r=t.getBoundingClientRect();return {title:t.querySelector('.hd-topic-title').textContent,images:t.querySelectorAll('img').length,bad:[...t.querySelectorAll('.hd-panel,p,img,table,.katex-display,.hd-topic-title')].filter(e=>{const b=e.getBoundingClientRect();return b.width>0&&(b.left<r.left-2||b.right>r.right+2||b.top<r.top-2||b.bottom>r.bottom+2)}).map(e=>e.className||e.tagName)};
  })''')
  assert len(info)==12 and sum(t['images'] for t in info)==24
  assert all(not t['bad'] for t in info),info
  plans=page.locator('section[data-theme]>.hd-dense').evaluate_all('es=>es.map(e=>JSON.parse(e.dataset.layoutPlan))')
  if not plans:plans=page.locator('.marpit>svg').evaluate_all('es=>es.map(e=>JSON.parse(e.querySelector(".hd-dense").dataset.layoutPlan))')
  if name=='adaptive':assert plans[1]['outer_family']=='rows-3-1',plans[1]
  for i,n in enumerate([5,7,13]):page.locator('.marpit>svg').nth(i).screenshot(path=root/'previews'/f'browser-{name}-{n}.png')
  reports.append(dict(name=name,seconds=round(time.monotonic()-start,2),topics=info,plans=plans,errors=errors));page.close()
 browser.close()
(root/'browser-validation.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2));print('Adaptive outer layouts and all 24 pictures verified.')
