-- Product semantics with Pandoc-native listings and fragile-frame handling.
local root = PANDOC_SCRIPT_FILE:match("^(.*[/\\])") or ""
local dense = dofile(root .. "dense.lua")
dofile(root .. "hypolatex.lua")
local product_div = Div
local product_header = Header
local number_headings = nil
local frame_number = 0
local function boolean_option(meta, name, fallback)
  local value = meta[name]
  if value == nil then return fallback end
  if type(value) == "boolean" then return value end
  local text = pandoc.utils.stringify(value):lower()
  if text == "true" then return true end
  if text == "false" then return false end
  error(name .. " must be true or false")
end
CodeBlock = nil
local function render_div(div)
  if div.classes:includes("table") then
    div.attributes.width = div.attributes.width or "0.8"
    div.attributes.density = div.attributes.density or "normal"
  end
  return product_div(div)
end
local function image(image)
  image.attributes.width = image.attributes.width or "80%"
  image.attributes.height = image.attributes.height or "45%"
  return image
end
return {
  { Pandoc = dense.validate },
  {
    traverse = "topdown",
    Div = function(div)
      if div.classes:includes("dense") then return dense.convert(div), false end
      if div.classes:includes("panel") then error(".panel must be inside .dense") end
    end,
  },
  {
    Meta = function(meta)
      number_headings = boolean_option(meta, "number_headings", nil)
      meta.hypo_number_figures = pandoc.MetaBool(boolean_option(meta, "number_figures", true))
      return meta
    end,
  },
  {
    traverse = "topdown",
    Div = function(div)
      if div.classes:includes("table") then return div, false end
    end,
    Table = function(tbl)
      -- The same backend/style serves ordinary and explicitly configured tables.
      return pandoc.Div({tbl}, pandoc.Attr("", {"table"}, {width="0.8"})), false
    end,
  },
  {
    Div = render_div, Image = image, Meta = Meta,
    Header = function(header)
      local keep_number = header.classes:includes("manual-number") or header.classes:includes("unnumbered")
      if number_headings == false and not header.classes:includes("unnumbered") then
        header.classes:insert("unnumbered")
      end
      if header.level == 3 and not header.classes:includes("fragile") then
        header.classes:insert("fragile")
      end
      header = product_header(header)
      if number_headings == true and header.level == 3 and not keep_number then
        frame_number = frame_number + 1
        table.insert(header.content, 1, pandoc.Space())
        table.insert(header.content, 1, pandoc.Str(tostring(frame_number) .. "."))
      end
      return header
    end,
  },
}
