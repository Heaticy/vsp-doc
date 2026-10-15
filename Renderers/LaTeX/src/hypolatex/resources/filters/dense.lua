-- Measured dense slide panels. All user text passes through Pandoc's writer.
local D = {}
local function escape(s)
  s=tostring(s or ''):gsub('\\','\\textbackslash{}')
  return s:gsub('([%%$#&_{}])','\\%1'):gsub('~','\\textasciitilde{}'):gsub('%^','\\textasciicircum{}')
end
local function number(attrs,key,default,min,max,integer)
  local n=tonumber(attrs[key] or default)
  if not n or n~=n or n<min or n>max or (integer and n%1~=0) then error('dense '..key..' must be in '..min..'..'..max) end
  return n
end
local function choice(attrs,key,default,allowed)
  local value=attrs[key] or default
  if not allowed[value] then error('dense: invalid '..key..' '..tostring(value)) end
  return value
end
local function checkattrs(attrs,allowed)
  for key in pairs(attrs) do if not allowed[key] then error('dense: unsupported attribute '..key) end end
end
local function path(src)
  if src=='' or src:find('[\\{}%%#%^~]') or src:match('^[/~]') or src:find(':') then error('dense image must use a plain relative path') end
  for part in src:gmatch('[^/]+') do if part=='..' or part=='.' then error('dense image must stay inside resource roots') end end
  return src
end
local function latex(blocks)
  return pandoc.write(pandoc.Pandoc(blocks),'latex',{wrap_text='none'})
end
local function centered(content)
  return '{\\centering '..content..'\\par}'
end
local function image(src,caption)
  return '\\noindent\\setbox0=\\hbox{\\includegraphics[width=\\linewidth,height=\\HypoDenseImageHeight,keepaspectratio]{'..path(src)..'}}\\typeout{HD-IMAGE: \\the\\wd0,\\the\\ht0}\\makebox[\\linewidth][c]{\\box0}' ..
    (caption~='' and '\\par\\vspace{1pt}'..centered('\\bfseries '..escape(caption)) or '')
end
local function visual(block)
  if block.t=='Table' or block.t=='Figure' then return true end
  if block.t=='Div' and (block.classes:includes('figure') or block.classes:includes('table')) then return true end
  return (block.t=='Para' or block.t=='Plain') and #block.content==1 and block.content[1].t=='Image'
end
local render
local function table_tex(tbl)
  local n=#tbl.colspecs
  local rows={}
  local function add(row,head)
    local cells={}
    for _,cell in ipairs(row.cells) do
      if cell.row_span~=1 or cell.col_span~=1 then error('dense: merged table cells are not supported') end
      local value=latex(cell.contents):gsub('\n+$','')
      table.insert(cells,(head and '\\bfseries ' or '')..value)
    end
    table.insert(rows,table.concat(cells,' & ')..' \\\\')
  end
  for _,row in ipairs(tbl.head.rows) do add(row,true) end
  for _,body in ipairs(tbl.bodies) do
    for _,row in ipairs(body.head) do add(row,true) end
    for _,row in ipairs(body.body) do add(row,false) end
  end
  for _,row in ipairs(tbl.foot.rows) do add(row,false) end
  local cols={};for _=1,n do table.insert(cols,'X[l]') end
  return '\\begin{tblr}{width=\\linewidth,colspec={'..table.concat(cols,' ')..'},colsep=2pt,rowsep=1.5pt,hlines={0.2pt,gray!45},row{1}={gray!12},cells={font=\\normalsize}}\n'..table.concat(rows,'\n')..'\n\\end{tblr}'
end
render=function(blocks)
  local out={}
  for _,block in ipairs(blocks) do
    if block.t=='Div' then
      if block.classes:includes('figure') then
        checkattrs(block.attributes,{src=true,caption=true,width=true,label=true,placement=true})
        if #block.content>0 then error('dense figure must be empty') end
        if block.identifier~='' or block.attributes.label then error('dense figures use panel ids; numbered figure references are not supported inside dense panels') end
        table.insert(out,image(block.attributes.src or '',block.attributes.caption or ''))
      elseif block.classes:includes('table') then
        checkattrs(block.attributes,{caption=true,width=true,kind=true,density=true,label=true})
        if block.attributes.caption then table.insert(out,centered('\\bfseries '..escape(block.attributes.caption))) end
        table.insert(out,render(block.content))
      else error('dense panels support text, lists, math, pictures and simple tables; unsupported .'..tostring(block.classes[1])) end
    elseif block.t=='Table' then table.insert(out,table_tex(block))
    elseif block.t=='CodeBlock' then error('code blocks and table-config are not supported inside dense panels')
    elseif block.t=='Figure' then
      -- Pandoc copies Markdown image alt text into both Image and Figure
      -- captions. Emit that caption once, on the enclosing figure.
      local caption=block.caption and block.caption.long and pandoc.utils.stringify(block.caption.long) or ''
      local content=pandoc.Pandoc(block.content):walk({Image=function(im)
        if caption~='' and pandoc.utils.stringify(im.caption)==caption then im.caption={};return im end
      end})
      table.insert(out,render(content.blocks))
      if block.caption and block.caption.long and #block.caption.long>0 then table.insert(out,centered('\\bfseries '..latex(block.caption.long))) end
    elseif (block.t=='Para' or block.t=='Plain') and #block.content==1 and block.content[1].t=='Image' then
      local im=block.content[1];table.insert(out,image(im.src,pandoc.utils.stringify(im.caption)))
    else
      local clean=pandoc.Pandoc({block}):walk({
        RawInline=function() error('raw content is not supported inside dense panels') end,
        RawBlock=function() error('raw content is not supported inside dense panels') end,
        Image=function() error('dense images must be on a separate paragraph') end,
        Note=function() error('footnotes are not supported inside dense panels') end,
      })
      table.insert(out,latex(clean.blocks))
    end
  end
  return table.concat(out,'\n\\par\n')
end
local function panelize(blocks)
  local result={};local content={};local title=nil;local id=''
  local function flush()
    if title~=nil or #content>0 then
      if #content==0 then error('dense: empty H5 panel') end
      table.insert(result,pandoc.Div(content,pandoc.Attr(id,{'panel'},title and {title=title} or {})))
    end
    content={};title=nil;id=''
  end
  for _,b in ipairs(blocks) do
    if b.t=='Header' and b.level==5 then flush();title=pandoc.utils.stringify(b.content);id=b.identifier
    elseif b.t=='Header' and b.level==4 then error('dense: nested H4 topics are not supported')
    elseif b.t=='Div' and b.classes:includes('panel') then flush();table.insert(result,b)
    else table.insert(content,b) end
  end
  flush();if #result==0 then error('dense: topic must contain content') end
  return result
end
local function topics_for(div)
  local headings=false;local explicit=false
  for _,b in ipairs(div.content) do
    headings=headings or (b.t=='Header' and b.level==4)
    explicit=explicit or (b.t=='Div' and b.classes:includes('topic'))
  end
  if headings and explicit then error('dense: use H4 or explicit topics, not both') end
  if not headings and not explicit then return div.content,nil end
  local raw={}
  if headings then
    local title=nil;local content={};local id=''
    local function flush()
      if title then table.insert(raw,pandoc.Div(content,pandoc.Attr(id,{'topic'},{title=title}))) end
    end
    for _,b in ipairs(div.content) do
      if b.t=='Header' and b.level==4 then flush();title=pandoc.utils.stringify(b.content);id=b.identifier;content={}
      else if not title then error('dense: place all content under H4 topics') end;table.insert(content,b) end
    end
    flush()
  else
    for _,b in ipairs(div.content) do
      if b.t~='Div' or not b.classes:includes('topic') then error('dense: do not mix topics and loose panels') end
      table.insert(raw,b)
    end
  end
  if #raw>8 then error('dense: at most 8 topics per page') end
  local all={};local topics={}
  for i,t in ipairs(raw) do
    checkattrs(t.attributes,{title=true,layout=true,after=true})
    if not t.attributes.title or t.attributes.title=='' then error('dense: topic title is required') end
    local topic={id=t.identifier~='' and t.identifier or 'topic-'..i,title=t.attributes.title,title_tex=escape(t.attributes.title),indices={},after=t.attributes.after or '',layout=choice(t.attributes,'layout',div.attributes.layout or 'auto',{auto=true,rows=true,columns=true,mosaic=true})}
    for _,panel in ipairs(panelize(t.content)) do table.insert(topic.indices,#all);table.insert(all,panel) end
    table.insert(topics,topic)
  end
  return all,topics
end
function D.convert(div)
  checkattrs(div.attributes,{layout=true,gap=true,fontsize=true,seed=true,columns=true,['column-weights']=true,['topic-order']=true})
  local config={layout=choice(div.attributes,'layout','auto',{auto=true,rows=true,columns=true,mosaic=true}),
    gap=number(div.attributes,'gap',1.5,.5,6), fontsize=number(div.attributes,'fontsize',7,4,14),seed=number(div.attributes,'seed',0,0,1000000,true),columns=number(div.attributes,'columns',0,0,4,true),column_weights=div.attributes['column-weights'] or '',topic_order=choice(div.attributes,'topic-order','auto',{auto=true,source=true})}
  local panels={}
  local members,topics=topics_for(div)
  if not topics and (div.attributes.columns or div.attributes['column-weights']) then error('dense: columns and column-weights require H4 topics or .topic blocks') end
  for _,panel in ipairs(members) do
    if panel.t~='Div' or not panel.classes:includes('panel') then error('dense must contain only .panel blocks') end
    if #panel.content==0 then error('dense panel cannot be empty') end
    checkattrs(panel.attributes,{title=true,flow=true,weight=true})
    local flow=choice(panel.attributes,'flow','auto',{auto=true,stack=true,beside=true})
    local first,rest={},{};local count=0
    for _,b in ipairs(panel.content) do
      if visual(b) then count=count+1;table.insert(first,b) else table.insert(rest,b) end
    end
    local stack=render(panel.content)
    local title=panel.attributes.title
    if title and title~='' then stack=centered('\\bfseries\\color{ThemeAccent}'..escape(title))..'\\vspace{1pt}\n'..stack end
    local variants={stack=stack}
    -- Repeated caption/image pairs may also share a row without changing pairs.
    local gallery=count>=2 and count<=4 and #panel.content==count*2 and flow=='auto'
    for i,b in ipairs(panel.content) do
      if (i%2==0 and not visual(b)) or (i%2==1 and b.t~='Para' and b.t~='Plain') then gallery=false end
    end
    if gallery then
      local parts={};local fraction=(1-.04*(count-1))/count
      for i=1,#panel.content,2 do
        table.insert(parts,'\\begin{minipage}[t]{'..fraction..'\\linewidth}\\vspace{0pt}\n'..centered(latex({panel.content[i]}))..'\n'..render({panel.content[i+1]})..'\n\\end{minipage}')
      end
      local lead=(title and title~='') and centered('\\bfseries\\color{ThemeAccent}'..escape(title))..'\\vspace{1pt}\n' or ''
      variants.gallery=lead..'\\noindent'..table.concat(parts,'\\hfill')
    end
    if count==1 and #rest>0 and flow~='stack' and visual(panel.content[1]) then
      local lead=(title and title~='') and centered('\\bfseries\\color{ThemeAccent}'..escape(title))..'\\vspace{1pt}\n' or ''
      variants.beside=lead..'\\noindent\\begin{minipage}[t]{.53\\linewidth}\\vspace{0pt}\n'..render(first)..'\n\\end{minipage}\\hfill\\begin{minipage}[t]{.43\\linewidth}\\vspace{0pt}\n'..render(rest)..'\n\\end{minipage}'
    end
    if flow=='beside' then
      if not variants.beside then error('beside panel requires exactly one picture/table and description text') end
      variants.stack=nil
    end
    local formulas={}
    pandoc.Pandoc(panel.content):walk({Math=function(m) table.insert(formulas,{text=m.text,display=m.mathtype=='DisplayMath'}) end})
    local text_units=0
    for _,cp in utf8.codes((title or '')..pandoc.utils.stringify(panel.content)) do text_units=text_units+(cp>255 and 1 or .52) end
    table.insert(panels,{id=panel.identifier~='' and panel.identifier or 'panel-'..(#panels+1),variants=variants,text_units=text_units,formulas=formulas,
      weight=number(panel.attributes,'weight',1,.25,4),kind=stack:find('\\includegraphics',1,true) and 'visual' or 'text'})
  end
  if #panels<1 or #panels>24 then error('dense requires 1..24 panels') end
  return pandoc.RawBlock('latex','%HYPO-DENSE '..pandoc.json.encode({config=config,panels=panels,topics=topics})..'\n')
end
function D.validate(doc)
  local seen=false;local other=false
  for _,block in ipairs(doc.blocks) do
    if block.t=='Header' and block.level<=3 then seen=false;other=false
    elseif block.t~='HorizontalRule' then
      local dense=block.t=='Div' and block.classes:includes('dense')
      if (dense and (seen or other)) or (seen and not dense) then error('A dense slide must contain exactly one .dense block and no other frame content; place descriptions inside panels') end
      if dense then seen=true else other=true end
    end
  end
end
return D
