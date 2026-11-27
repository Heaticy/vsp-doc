-- Handout/sheet authoring guard. Handouts are plain Markdown plus registered
-- HypoDoc blocks; anything else degrades gracefully: raw HTML/TeX is dropped
-- (its text kept where possible) and reported, never silently trusted.
local root = PANDOC_SCRIPT_FILE:match("^(.*[/\\])") or ""
local common = dofile(root .. "common.lua")

local function raw(node)
  common.diagnostic("IGNORED_DIRECTIVE",
    "Handouts ignore raw " .. node.format .. " (" .. node.text:sub(1, 40):gsub("%s+", " ")
      .. "); use Markdown and registered HypoDoc blocks.")
  return {}
end

function Pandoc(doc)
  return doc:walk({RawBlock = raw, RawInline = raw, Span = function(span)
    common.diagnostic("IGNORED_DIRECTIVE", "Handouts ignore custom inline spans; use Markdown bold. Text was kept.")
    return span.content
  end})
end
