-- Renderer-owned presentation. Notes and links use existing Markdown syntax.
local stringify = pandoc.utils.stringify
local function safe_id(id)
  if not id:match("^[%w][%w:_.%-]*$") then error("invalid note identifier: " .. id) end
  return id
end

function Pandoc(doc)
  local notes, ordinal = {}, 0
  doc:walk({traverse = "topdown", Div = function(div)
    if div.classes[1] == "note" and div.identifier ~= "" then
      local id = safe_id(div.identifier)
      if notes[id] then error("duplicate note identifier: " .. id) end
      ordinal = ordinal + 1
      notes[id] = ordinal
    end
  end})
  -- Resolve links before table cells are rendered into LaTeX.
  doc = doc:walk({Link = function(link)
    local id = link.target:match("^#(.+)$")
    if id and notes[id] then
      return pandoc.RawInline("latex", "\\HypoSheetRef{" .. id .. "}{" .. notes[id] .. "}")
    end
    if id and (stringify(link.content) == "说明" or stringify(link.content):match("^%d+$")) then
      error("note reference does not exist: " .. id)
    end
  end, Div = function(div)
    if div.classes[1] == "ref" then
      local id = div.attributes.target or ""
      if notes[id] then return pandoc.RawBlock("latex", "\\HypoSheetRef{" .. id .. "}{" .. notes[id] .. "}") end
    end
  end})
  doc = doc:walk({Div = function(div)
    local number = div.classes[1] == "note" and notes[div.identifier]
    if not number then return nil end
    local blocks = pandoc.List({pandoc.RawBlock("latex", "\\begin{HypoSheetNote}{" .. div.identifier .. "}{" .. number .. "}")})
    for _, block in ipairs(div.content) do blocks:insert(block) end
    blocks:insert(pandoc.RawBlock("latex", "\\end{HypoSheetNote}"))
    return blocks
  end})
  doc.meta.number_headings = false
  return doc
end
