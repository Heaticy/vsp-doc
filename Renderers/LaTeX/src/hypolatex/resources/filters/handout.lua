-- Handout authoring guard. Its directive/attribute vocabulary is a generated
-- projection of HypoDoc-Spec, not an independent set of CSS classes.
local dir = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local file = assert(io.open(pandoc.path.join({dir, "..", "documents", "directives.json"}), "r"))
local registry = pandoc.json.decode(file:read("*a")); file:close()

local function raw(node)
  error("Handouts do not accept raw " .. node.format .. "; use Markdown and registered HypoDoc blocks.")
end

function Pandoc(doc)
  doc:walk({RawBlock = raw, RawInline = raw, Span = function()
    error("Handouts do not accept custom inline spans; use Markdown bold.")
  end, Div = function(div)
    local name = div.classes[1]
    local feature = registry.directives[name or ""]
    if #div.classes ~= 1 or not feature then
      error("Unknown handout directive: " .. table.concat(div.classes, " ") .. "; use a registered HypoDoc block.")
    end
    for key, _ in pairs(div.attributes) do
      if not feature.attributes[key] then error("Unsupported attribute on " .. name .. ": " .. key) end
    end
    for key, spec in pairs(feature.attributes) do
      local value = div.attributes[key]
      if spec.required and (not value or value == "") then error(name .. " requires " .. key) end
      if value and spec.values then
        local found = false
        for _, allowed in ipairs(spec.values) do if value == allowed then found = true end end
        if not found then error("Invalid " .. name .. " " .. key .. ": " .. value) end
      end
    end
    if feature.requires_id and div.identifier == "" then error(name .. " requires an ID") end
    if feature.empty and #div.content > 0 then error(name .. " must be empty") end
  end})
  return doc
end
