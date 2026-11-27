-- Shared helpers for every HypoDoc Lua filter.
-- The directive registry (documents/directives.json) is the single source of
-- truth for block names and attributes. Unknown blocks and attributes never
-- stop a build: they are unwrapped / dropped and reported on stderr with a
-- machine-readable line that the Python side turns into diagnostics.
local M = {}

local dir = pandoc.path.directory(PANDOC_SCRIPT_FILE)
local handle = assert(io.open(pandoc.path.join({dir, "..", "documents", "directives.json"}), "r"))
local registry = pandoc.json.decode(handle:read("*a"))
handle:close()

M.directives = registry.directives
M.aliases = {}
for name, spec in pairs(M.directives) do
  for _, alias in ipairs(spec.aliases or {}) do
    M.aliases[alias] = name
  end
end

function M.canonical(name)
  if name == nil then return nil end
  return M.aliases[name] or name
end

function M.spec(name)
  return M.directives[M.canonical(name) or ""]
end

local seen = {}
function M.diagnostic(code, message)
  local line = code .. "\t" .. tostring(message):gsub("[\r\n\t]+", " ")
  if seen[line] then return end
  seen[line] = true
  io.stderr:write("HYPODOC-DIAGNOSTIC\t" .. line .. "\n")
end

-- Attributes that are never reported: internal bookkeeping and HTML hooks.
local function silent_attribute(key)
  return key:sub(1, 1) == "_" or key:sub(1, 5) == "data-"
end

-- Drop attributes the registry does not declare for this directive.
function M.filter_attributes(div, name)
  local spec = M.spec(name)
  if spec == nil or spec.attributes == "any" then return div end
  local allowed = spec.attributes or {}
  local drop = {}
  for key, _ in pairs(div.attributes) do
    if not allowed[key] and not silent_attribute(key) then
      drop[#drop + 1] = key
    end
  end
  table.sort(drop)
  for _, key in ipairs(drop) do
    M.diagnostic("IGNORED_ATTRIBUTE",
      "Ignored unsupported attribute '" .. key .. "' on ." .. name .. " block.")
    div.attributes[key] = nil
  end
  return div
end

function M.unwrap(div, name)
  M.diagnostic("IGNORED_DIRECTIVE",
    "Unknown block '." .. tostring(name) .. "' was unwrapped; its content is kept.")
  return div.content
end

function M.language(meta)
  local value = pandoc.utils.stringify((meta or {}).hypo_lang or "")
  if value == "en" then return "en" end
  return "zh"
end

function M.label(name, lang)
  local spec = M.spec(name)
  if spec == nil or spec.label == nil then return name end
  return spec.label[lang] or spec.label.zh or name
end

M.reference_prefixes = {
  zh = {figure = "图", table = "表", question = "题", note = "说明", qa = "题"},
  en = {figure = "Figure", table = "Table", question = "Question", note = "Note", qa = "Question"},
}

local CHECKED, UNCHECKED = "\226\152\146", "\226\152\144"

-- A Markdown task list item ("- [x] text") parses to a leading ☒/☐ Str.
function M.task_state(item)
  local first = item[1]
  if first == nil or (first.t ~= "Plain" and first.t ~= "Para") then return nil end
  local lead = first.content[1]
  if lead == nil or lead.t ~= "Str" then return nil end
  if lead.text == CHECKED then return true end
  if lead.text == UNCHECKED then return false end
  return nil
end

function M.strip_task_marker(item)
  local first = item[1]
  local content = pandoc.List(first.content)
  content:remove(1)
  if content[1] and content[1].t == "Space" then content:remove(1) end
  local blocks = pandoc.List(item)
  blocks[1] = first.t == "Para" and pandoc.Para(content) or pandoc.Plain(content)
  return blocks
end

function M.is_task_list(block)
  if block == nil or block.t ~= "BulletList" or #block.content == 0 then return false end
  for _, item in ipairs(block.content) do
    if M.task_state(item) == nil then return false end
  end
  return true
end

-- Convert "- [x]/- [ ]" task lists inside a choice qa into canonical
-- choices/choice blocks plus an answer selection.
function M.expand_choice_sugar(div)
  local kind = div.attributes.kind
  if kind ~= "single-choice" and kind ~= "multiple-choice" then return div end
  for _, block in ipairs(div.content) do
    if block.t == "Div" and block.classes[1] == "choices" then return div end
  end
  local content, selected, found = pandoc.List(), {}, false
  local id = div.identifier ~= "" and div.identifier or "qa"
  for _, block in ipairs(div.content) do
    if not found and M.is_task_list(block) then
      found = true
      local choices = pandoc.List()
      for index, item in ipairs(block.content) do
        local choice_id = id .. "-" .. string.char(96 + index)
        if M.task_state(item) then selected[#selected + 1] = choice_id end
        choices:insert(pandoc.Div(M.strip_task_marker(item), pandoc.Attr(choice_id, {"choice"})))
      end
      content:insert(pandoc.Div(choices, pandoc.Attr("", {"choices"})))
    else
      content:insert(block)
    end
  end
  if not found then return div end
  local has_question, answer = false, nil
  for _, block in ipairs(content) do
    if block.t == "Div" and block.classes[1] == "question" then has_question = true end
    if block.t == "Div" and block.classes[1] == "answer" then answer = block end
  end
  if not has_question then
    -- Loose stem paragraphs before the options become the question.
    local stem, rest = pandoc.List(), pandoc.List()
    for _, block in ipairs(content) do
      if block.t == "Div" and (block.classes[1] == "choices" or block.classes[1] == "answer"
          or block.classes[1] == "solution" or block.classes[1] == "hint") then
        rest:insert(block)
      elseif #rest == 0 then
        stem:insert(block)
      else
        rest:insert(block)
      end
    end
    content = pandoc.List({pandoc.Div(stem, pandoc.Attr("", {"question"}))})
    content:extend(rest)
  end
  if #selected > 0 then
    if answer == nil then
      answer = pandoc.Div({}, pandoc.Attr("", {"answer"}))
      content:insert(answer)
    end
    if (answer.attributes.choices or "") == "" then
      answer.attributes.choices = table.concat(selected, ",")
    end
  end
  div.content = content
  return div
end

return M
