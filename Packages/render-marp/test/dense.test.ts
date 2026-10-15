import {it,expect} from 'vitest';
import {createHash} from 'node:crypto';
import {renderSlides,exportHtml} from '../src';
const body='---\nprofile: beamer\ntitle_page: false\n---\n### Page\n:::: {.dense layout="auto"}\n::: {.panel #text title="说明"}\nDescription\n:::\n::: {.panel #table}\n| A | B |\n|---|---|\n|1|2|\n:::\n::::';
it('preserves grouped content and exports only the trusted CSP-hashed runtime',()=>{
 const deck=renderSlides(body);expect(deck.html).toHaveLength(1);expect(deck.html[0]).toContain('class="hd-panel"');expect(deck.html[0]).toContain('Description');
 const html=exportHtml(deck);const script=/<script>([\s\S]*?)<\/script>/.exec(html)![1]!;
 expect(html).toContain(`script-src 'sha256-${createHash('sha256').update(script).digest('base64')}'`);
 expect(html).not.toContain("script-src 'unsafe-inline'");
 expect(exportHtml(renderSlides('### Plain\nText'))).not.toContain('<script>');
});
it('escapes attributes rather than interpreting panel titles as markup',()=>{
 const deck=renderSlides(body.replace('title="说明"',"title='</script><img src=x onerror=alert(1)>'"));
 expect(deck.html[0]).not.toContain('<img src=x');expect(deck.html[0]).toContain('&lt;/script&gt;');
});
it('rejects ungrouped text, empty groups, and multiple dense roots',()=>{
 expect(()=>renderSlides(body.replace('::: {.panel #text', 'Extra\n::: {.panel #text'))).toThrow();
 expect(()=>renderSlides(body.replace('Description',''))).toThrow();
 expect(()=>renderSlides(body+'\n\nLoose text')).toThrow(/dense/);
});
