"""Offline Reveal.js slide builds using the same Markdown and external theme."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
from html import escape
from importlib import resources
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from hypodoc import components, document_options, resource_files, slide_resources, slides, themes
from hypodoc.configuration import load_frontmatter


class WebSlidesError(RuntimeError):
    pass


@dataclass(frozen=True)
class WebBuildResult:
    input_path: Path
    output_path: Path


class Renderer:
    def __init__(self, source: Path, target: Path, theme: Path | str, config: dict, theme_digest: str = ""):
        self.source, self.target, self.theme, self.config = source, target, theme, config
        self.theme_digest = theme_digest
        self.roots = resource_files._resource_roots(source, ())
        self.widgets: set[str] = set()
        self.copied: dict[str,str] = {}
        self.photo_styles: list[dict] = []
        self.photo_index = 0
        self.level = ""

    def asset(self, reference: str, theme_asset=False) -> str:
        if reference.startswith(("https://", "http://", "data:")):
            return reference
        key = ("theme:" if theme_asset else "") + reference
        if key in self.copied: return self.copied[key]
        origin = (self.theme / reference if theme_asset and isinstance(self.theme, Path) else resource_files._resolve_resource(reference, self.roots))
        if origin is None or not origin.is_file(): return ""
        suffix = origin.suffix.lower()
        name = hashlib.sha256(key.encode()).hexdigest()[:12] + "-" + origin.name
        destination = self.target / "assets" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if suffix == ".pdf":
            destination = destination.with_suffix(".svg")
            result = subprocess.run(["pdftocairo", "-svg", str(origin), str(destination)], capture_output=True, text=True)
            if result.returncode: raise WebSlidesError(f"PDF to SVG failed: {origin}\n{result.stderr}")
        else: shutil.copy2(origin, destination)
        path = destination.relative_to(self.target).as_posix()
        self.copied[key] = path
        return path

    def inlines(self, nodes: list) -> str:
        out=[]
        for n in nodes:
            t,c=n['t'],n.get('c')
            if t=='Str':out.append(escape(c))
            elif t in {'Space','SoftBreak'}:out.append(' ')
            elif t=='LineBreak':out.append('<br>')
            elif t=='Strong':out.append('<strong>'+self.inlines(c)+'</strong>')
            elif t=='Emph':out.append('<em>'+self.inlines(c)+'</em>')
            elif t=='Code':out.append('<code>'+escape(c[1])+'</code>')
            elif t=='Math':out.append('<span class="math">'+escape(c[1])+'</span>')
            elif t=='Link':out.append('<a href="'+escape(c[2][0],quote=True)+'">'+self.inlines(c[1])+'</a>')
            elif t=='Image':
                a=dict(c[0][2]); url=self.asset(c[2][0]); styles=[]
                for k in ('width','height'):
                    if k in a:styles.append(k+':'+self.dimension(a[k]))
                out.append('<img src="'+escape(url,quote=True)+'" alt="'+escape(components.plain(c[1]),quote=True)+'" style="'+';'.join(styles)+'"'+self.html_attrs(c[0],exclude={'width','height'})+'>')
            elif t=='Span':out.append('<span'+self.html_attrs(c[0])+'>'+self.inlines(c[1])+'</span>')
            elif t=='Quoted':out.append('“'+self.inlines(c[1])+'”')
            elif t=='RawInline' and c[0] in {'html','html5'}:out.append(c[1])
        return ''.join(out)

    @staticmethod
    def dimension(value: str) -> str:
        match=re.fullmatch(r'([\d.]+)mm',value)
        return f'{float(match[1])*12:g}px' if match else value

    @staticmethod
    def html_attrs(attr,exclude=()):
        identifier,classes,values=attr; out=[]
        if identifier:out.append('id="'+escape(identifier,quote=True)+'"')
        if classes:out.append('class="'+escape(' '.join(classes),quote=True)+'"')
        for k,v in values:
            if k in exclude:continue
            out.append(escape(k,quote=True)+'="'+escape(v,quote=True)+'"')
        return (' '+' '.join(out)) if out else ''

    def blocks(self,nodes: list) -> str:
        out=[]
        for n in nodes:
            t,c=n['t'],n.get('c')
            if t in {'Para','Plain'}:out.append('<p>'+self.inlines(c)+'</p>')
            elif t=='Div':out.append(self.div(n))
            elif t=='BulletList':out.append('<ul>'+''.join('<li>'+self.blocks(x)+'</li>' for x in c)+'</ul>')
            elif t=='OrderedList':out.append('<ol>'+''.join('<li>'+self.blocks(x)+'</li>' for x in c[1])+'</ol>')
            elif t=='CodeBlock':
                if 'tikz' in c[0][1] or 'latex' in c[0][1]:out.append(self.diagram(c[1]))
                else:out.append('<pre'+self.html_attrs(c[0])+'><code>'+escape(c[1])+'</code></pre>')
            elif t=='RawBlock' and c[0] in {'html','html5'}:out.append(c[1])
            elif t=='BlockQuote':out.append('<blockquote>'+self.blocks(c)+'</blockquote>')
            elif t=='Header':out.append(f'<h{c[0]}>'+self.inlines(c[2])+f'</h{c[0]}>')
            elif t=='Table':
                out.append(components.write_nodes([n],'html5'))
            elif t=='RawBlock' and c[0] in {'latex','tex'} and '\\begin{tikzpicture}' in c[1]:out.append(self.diagram(c[1]))
        return '\n'.join(out)

    def div(self,n:dict) -> str:
        cl,a=components.attrs(n); children=n['c'][1]
        if 'pdf-only' in cl:return ''
        if 'web-only' in cl:return self.blocks(children)
        if 'motion' in cl:
            poster=self.asset(a.get('poster','')); video=self.asset(a.get('src',''))
            image='<img src="'+escape(poster,quote=True)+'" alt="'+escape(a.get('alt',''),quote=True)+'">'
            if not video:return '<div class="motion">'+image+'</div>'
            return '<div class="motion"><video autoplay loop muted playsinline poster="'+escape(poster,quote=True)+'" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><source src="'+escape(video,quote=True)+'"></video><div hidden>'+image+'</div></div>'
        if 'web' in cl and 'widget' in a:
            widget=a['widget']
            if not re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*',widget):raise WebSlidesError('Invalid widget name: '+widget)
            self.widgets.add(widget)
            # Existing local-file attribute values are copied verbatim to the
            # same relative URL; the custom element receives unchanged values.
            for value in a.values():
                origin=resource_files._resolve_resource(value,self.roots)
                destination=resource_files._destination_path(self.target,value)
                if origin and destination:
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(origin,destination)
            attributes=' '.join(escape(k,quote=True)+'="'+escape(v,quote=True)+'"' for k,v in a.items() if k!='widget')
            fallback=self.blocks(children)
            return f'<div class="widget-host" data-widget="{widget}"><si-{widget} {attributes} hidden></si-{widget}><div class="widget-fallback">{fallback}</div></div>'
        name=next((x for x in cl if x in self.config.get('components',{})),cl[0] if cl else '')
        spec=self.config.get('components',{}).get(name,{})
        if 'variants' in spec:
            layout=a.get('layout',a.get('kind','default'))
            if layout not in spec['variants']:raise WebSlidesError(f'Unknown {name} layout: {layout}')
            spec={**spec,**spec['variants'][layout]}
        if a.get('level'):self.level=a['level']
        saved_styles,saved_index=self.photo_styles,self.photo_index
        if 'photos' in spec:self.photo_styles=spec['photos'];self.photo_index=0
        if spec.get('image_container'):
            style=self.photo_styles[self.photo_index] if self.photo_index<len(self.photo_styles) else {'viewport':spec.get('viewport',{})}
            self.photo_index+=1
            viewport=';'.join(k+':'+self.dimension(str(v)) for k,v in style.get('viewport',{}).items())
            content=self.blocks(children)
            if viewport:content='<div class="photo-viewport" style="'+escape(viewport,quote=True)+'">'+content+'</div>'
            caption='<figcaption>'+escape(a['caption'])+'</figcaption>' if a.get('caption') else ''
            return '<figure'+self.html_attrs(n['c'][0])+(' style="'+escape(style.get('style',''),quote=True)+'"' if style.get('style') else '')+'>'+content+caption+'</figure>'
        content=self.blocks(children)
        if spec.get('html_asset'):
            from string import Template
            asset=self.asset(Template(spec['html_asset']).safe_substitute({**spec.get('defaults',{}),**a}),theme_asset=True);content='<figure class="theme-figure"><img src="'+escape(asset,quote=True)+'"></figure>'+content
        self.photo_styles,self.photo_index=saved_styles,saved_index
        tag=spec.get('html','div')
        # Theme templates optionally arrange semantic slots without presentation attrs in source.
        if spec.get('html_template'):
            from string import Template
            values={key:escape(str(value),quote=True) for key,value in a.items()}
            values['content']=content
            self.photo_styles,self.photo_index=spec.get('photos',[]),0
            for slot in spec.get('slots',[]):
                matches=[x for x in children if x.get('t')=='Div' and slot['class'] in components.attrs(x)[0]]
                selected=matches[slot.get('index',0)] if len(matches)>slot.get('index',0) else None
                if selected:
                    mode=slot.get('mode')
                    values[slot['key']]=(escape(components.attrs(selected)[1].get(slot.get('field',''),'')) if mode=='attribute' else self.div(selected) if mode=='image' else ' '.join(self.inlines(block['c']) for block in selected['c'][1] if block.get('t') in {'Para','Plain'}) if mode=='inline' else self.blocks(selected['c'][1]))
                else:values[slot['key']]=''
            content=Template(spec['html_template']).safe_substitute(values)
            self.photo_styles,self.photo_index=saved_styles,saved_index
        return '<'+tag+self.html_attrs(n['c'][0])+'>'+content+'</'+tag+'>'

    def diagram(self, code:str) -> str:
        if not isinstance(self.theme,Path):raise WebSlidesError('TikZ diagrams need an external theme with diagram-preamble.tex.')
        preamble=self.theme/'web'/'diagram-preamble.tex'
        if not preamble.is_file():raise WebSlidesError('Theme must provide web/diagram-preamble.tex for TikZ diagrams.')
        digest=hashlib.sha256((code+preamble.read_text()+self.theme_digest).encode()).hexdigest()[:16]
        output=self.target/'assets'/('tikz-'+digest+'.svg');output.parent.mkdir(parents=True,exist_ok=True)
        if not output.exists():
            with tempfile.TemporaryDirectory(prefix='hypodoc-tikz-') as directory:
                work=Path(directory);shutil.copytree(self.theme,work/'theme')
                tex='\\documentclass[tikz,border=0pt]{standalone}\n'+preamble.read_text()+'\n\\begin{document}\n'+code+'\n\\end{document}\n'
                (work/'diagram.tex').write_text(tex)
                result=subprocess.run(['xelatex','-interaction=nonstopmode','-halt-on-error','diagram.tex'],cwd=work,capture_output=True,text=True)
                if result.returncode:raise WebSlidesError('TikZ compilation failed:\n'+result.stdout[-4000:])
                result=subprocess.run(['pdftocairo','-svg',str(work/'diagram.pdf'),str(output)],capture_output=True,text=True)
                if result.returncode:raise WebSlidesError('TikZ SVG conversion failed:\n'+result.stderr)
        return '<img class="tikz-diagram" src="'+output.relative_to(self.target).as_posix()+'" alt="Diagram">'


def build_html(input_path:Path|str,output_path:Path|str,theme:str|None=None)->WebBuildResult:
    source=Path(input_path).expanduser().resolve();target=Path(output_path).expanduser().resolve()
    if target.suffix.lower() in {'.html','.htm'}:directory=target.parent;index=target
    else:directory=target;index=directory/'index.html'
    if directory==source.parent:raise WebSlidesError('Choose a separate output directory for the browser deck.')
    opts=document_options.resolve_document_options(source)
    if opts.document_type!='beamer':raise WebSlidesError('HTML slides require profile: beamer.')
    selected=themes.resolve_theme(source,override=theme,document_type='beamer')
    payload=slide_resources._external_files(selected) if isinstance(selected,Path) else {}
    fingerprint=hashlib.sha256()
    for path,data in sorted(payload.items()):
        fingerprint.update(path.as_posix().encode()+b'\0'+len(data).to_bytes(8,'big')+data)
    config=components.load_theme(selected)
    directory.mkdir(parents=True,exist_ok=True)
    runtime=Path(str(resources.files('hypodoc').joinpath('resources/web')))
    shutil.copytree(runtime,directory/'vendor',dirs_exist_ok=True)
    if isinstance(selected,Path) and (selected/'web').is_dir():shutil.copytree(selected/'web',directory/'theme',dirs_exist_ok=True)
    renderer=Renderer(source,directory,selected,config,fingerprint.hexdigest())
    metadata=load_frontmatter(source); normalized=str(slides.normalize_slides_markdown(source));document=components.pandoc_json(normalized)
    frames=[];current=None;section=''
    for node in document['blocks']:
        if node['t']=='Header' and node['c'][0] in {1,2}:
            section=components.plain(node['c'][2]);continue
        if node['t']=='HorizontalRule':continue
        if node['t']=='Header' and node['c'][0]==3:
            current={'title':renderer.inlines(node['c'][2]),'section':section,'blocks':[],'attrs':node['c'][1]};frames.append(current)
        elif current is not None:current['blocks'].append(node)
    slide_options=slides.resolve_slide_options(source)
    total=len(frames);htmlslides=[]
    settings=config.get('web',{});logo=renderer.asset(settings.get('logo','logo-white.png'),theme_asset=True) if isinstance(selected,Path) else ''
    light_logo=renderer.asset(settings.get('logo_light',settings.get('logo','logo-red.pdf')),theme_asset=True) if isinstance(selected,Path) else logo
    logo_attributes=' data-logo-dark="'+escape(logo,quote=True)+'" data-logo-light="'+escape(light_logo or logo,quote=True)+'"'
    title=escape(str(metadata.get('title','Slides')));subtitle=escape(str(metadata.get('subtitle','')))
    if slide_options.title_page:
        htmlslides.append('<section class="cover" data-auto-animate><div class="cover-content">'+('<img class="cover-logo" src="'+logo+'"'+logo_attributes+'>' if logo else '')+'<h1>'+title+'</h1><p class="course">'+escape(settings.get('course',str(metadata.get('short_title',''))))+'</p><h2>'+subtitle+'</h2><p>'+escape(str(metadata.get('author','')))+'</p><small>'+escape(str(metadata.get('institute','')))+' · '+escape(str(metadata.get('date','')))+'</small></div><div class="cover-art"></div></section>')
    def frame_level(value):
        if isinstance(value, dict):
            if value.get('t') == 'Div' and components.attrs(value)[1].get('level'):
                return components.attrs(value)[1]['level']
            for child in value.values():
                found=frame_level(child)
                if found:return found
        elif isinstance(value,list):
            for child in value:
                found=frame_level(child)
                if found:return found
        return ''
    level_targets={frame_level(frame['blocks']):i+int(slide_options.title_page) for i,frame in enumerate(frames) if frame_level(frame['blocks'])}
    for number,frame in enumerate(frames,1):
        renderer.level='';content=renderer.blocks(frame['blocks']);level=renderer.level
        footer=escape(str(metadata.get('short_title','')))+' <span class="footer-separator">|</span> '+subtitle
        if level:
            labels=settings.get('levels',[])
            footer='<div class="level-bar">'+''.join('<button type="button" data-level-target="'+str(level_targets.get(str(i),0))+'"'+(' class="active" aria-current="step"' if str(i)==level else '')+'>'+escape(label)+'</button>' for i,label in enumerate(labels,1))+'</div>'
        frameattrs=copy_attr=frame['attrs'];identifier,classes,pairs=frameattrs
        # Reveal auto-animate remains native: same data-id across adjacent slides.
        sectionattrs=renderer.html_attrs([identifier,['lecture-slide',*classes],[*pairs,('data-auto-animate','')]],exclude={'fragile'})
        htmlslides.append('<section'+sectionattrs+'><header><div class="heading"><div class="eyebrow">'+escape(frame['section'])+'</div><h2>'+frame['title']+'</h2></div>'+('<img class="header-logo" src="'+logo+'"'+logo_attributes+'>' if logo else '')+'</header><main><div class="slide-content">'+content+'</div></main><footer><div>'+footer+'</div><span class="page-number">'+str(number)+' / '+str(total)+'</span></footer></section>')
    modules=[]
    for widget in sorted(renderer.widgets):
        file=directory/'theme'/'widgets'/(widget+'.js')
        if file.is_file():modules.append(f"import('./theme/widgets/{widget}.js').catch(error => console.warn('Widget {widget}:', error));")
    theme_stylesheet='<link rel="stylesheet" href="theme/theme.css">' if (directory/'theme/theme.css').is_file() else ''
    document_html='''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title>
<link rel="stylesheet" href="vendor/reveal/reveal.css"><link rel="stylesheet" href="vendor/slides.css">
'''+theme_stylesheet+'''</head><body>
<button class="palette-toggle" aria-label="Toggle light theme" title="Toggle light theme">◐</button>
<div class="reveal"><div class="slides">'''+''.join(htmlslides)+'''</div></div>
<script src="vendor/reveal/reveal.js"></script><script>
const deck = new Reveal({width:1920,height:1080,margin:0,hash:true,center:false,transition:'fade',backgroundTransition:'fade',autoAnimateDuration:0.75,autoAnimateEasing:'ease-in-out',controls:true,progress:true,slideNumber:false});
window.Reveal = deck;
deck.initialize();
document.querySelectorAll('[data-level-target]').forEach(button=>button.onclick=()=>deck.slide(Number(button.dataset.levelTarget)));
function setPalette(light){const palette=light?'light':'dark';document.documentElement.classList.toggle('light',light);document.documentElement.dataset.theme=palette;document.querySelector('.palette-toggle').setAttribute('aria-pressed',String(light));document.querySelectorAll('.widget-host>:first-child').forEach(widget=>widget.setAttribute('theme',palette));document.querySelectorAll('[data-logo-dark]').forEach(image=>image.src=light?image.dataset.logoLight:image.dataset.logoDark);}
setPalette(false);document.querySelector('.palette-toggle').onclick=()=>setPalette(!document.documentElement.classList.contains('light'));
for(const host of document.querySelectorAll('.widget-host')){const name='si-'+host.dataset.widget;customElements.whenDefined(name).then(()=>{host.querySelector(name).hidden=false;host.querySelector('.widget-fallback').hidden=true;});}
function activate(){document.querySelectorAll('.widget-host').forEach(host=>{const active=host.closest('section').classList.contains('present');host.querySelector('si-'+host.dataset.widget).dispatchEvent(new CustomEvent(active?'slideenter':'slideleave'));});}
function fitSlide(){const main=deck.getCurrentSlide()?.querySelector('main');const content=main?.querySelector('.slide-content');if(!content||content.querySelector('.widget-host'))return;content.style.transform='none';const scale=Math.min(1,main.clientWidth/content.scrollWidth,main.clientHeight/content.scrollHeight);content.style.transform=`scale(${scale})`;}
deck.on('slidechanged',()=>{activate();fitSlide()});deck.on('ready',()=>{activate();fitSlide()});window.addEventListener('resize',fitSlide);document.fonts.ready.then(fitSlide);window.addEventListener('load',fitSlide);
</script><script type="module">'''+''.join(modules)+'''</script></body></html>'''
    index.write_text(document_html,encoding='utf-8')
    return WebBuildResult(source,index)
