"""External-theme components shared by LaTeX and browser slides.

The JSON interface is intentionally declarative: the theme owns names, templates,
attributes and styles. HypoDoc only walks Pandoc nodes and substitutes values.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
from string import Template


class ComponentError(ValueError):
    pass


_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#", "$": r"\$",
    "%": r"\%", "&": r"\&", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
}


def latex_escape(text: str) -> str:
    """Escape every LaTeX special character in literal text."""
    return "".join(_LATEX_ESCAPES.get(char, char) for char in text)


def pandoc_json(text: str) -> dict:
    result = subprocess.run(["pandoc", "-f", "markdown+fenced_divs+bracketed_spans+raw_attribute", "-t", "json"], input=text, text=True, capture_output=True)
    if result.returncode:
        raise ComponentError(result.stderr)
    return json.loads(result.stdout)


def write_nodes(nodes: list, fmt: str = "latex") -> str:
    document = {"pandoc-api-version": [1, 23, 1], "meta": {}, "blocks": nodes}
    # Use the installed Pandoc's API version (Pandoc versions differ here).
    document["pandoc-api-version"] = pandoc_json("")["pandoc-api-version"]
    result = subprocess.run(["pandoc", "-f", "json", "-t", fmt, "--wrap=none", "--listings"], input=json.dumps(document), text=True, capture_output=True)
    if result.returncode:
        raise ComponentError(result.stderr)
    return result.stdout.rstrip("\n")


def load_theme(theme: str | Path) -> dict:
    if not isinstance(theme, Path) or not (theme / "components.json").is_file():
        return {}
    return json.loads((theme / "components.json").read_text())


def attrs(node: dict) -> tuple[list[str], dict[str, str]]:
    attr = node["c"][0]
    return attr[1], dict(attr[2])


def plain(nodes: list) -> str:
    result = []
    for n in nodes:
        t, c = n.get("t"), n.get("c")
        if t == "Str": result.append(c)
        elif t in {"Space", "SoftBreak", "LineBreak"}: result.append(" ")
        elif t == "Code": result.append(c[1])
        elif t in {"Span", "Link"}: result.append(plain(c[1]))
        elif isinstance(c, list): result.append(plain([x for x in c if isinstance(x, dict)]))
    return "".join(result)


class LatexRenderer:
    def __init__(self, config: dict):
        self.config = config
        self.components = config.get("components", {})
        self.tokens = config.get("tokens", {})

    def inline(self, nodes: list) -> str:
        out = []
        for node in nodes:
            t, c = node["t"], node.get("c")
            if t == "Span" and any(k in self.components for k in c[0][1]):
                out.append(self.component(node, inline=True))
            elif t == "Str":
                out.append(latex_escape(c))
            elif t in {"Space", "SoftBreak"}: out.append(" ")
            elif t == "LineBreak": out.append(r"\\")
            elif t == "Strong": out.append(r"\textbf{" + self.inline(c) + "}")
            elif t == "Emph": out.append(r"\emph{" + self.inline(c) + "}")
            elif t == "Code": out.append(r"\texttt{" + latex_escape(c[1]) + "}")
            elif t == "Quoted":
                # Typography can be expressed explicitly by a theme component.
                out.append((r"\textquotedblleft " if c[0]["t"] == "DoubleQuote" else "`") + self.inline(c[1]) + (r"\textquotedblright" if c[0]["t"] == "DoubleQuote" else "'"))
            elif t == "Image":
                a = dict(c[0][2]); width = a.get("width", "80%"); height = a.get("height", "46%")
                def dim(value, axis):
                    if value.endswith("%"):
                        return f"{float(value[:-1])/100:g}\\{'textwidth' if axis == 'width' else 'textheight'}"
                    return value
                out.append("\n\n\\includegraphics[width=" + dim(width, "width") + ",height=" + dim(height, "height") + "]{" + c[2][0] + "}\n\n")
            elif t == "RawInline": out.append(c[1] if c[0] in {"latex", "tex"} else "")
            elif t == "Math":
                display = c[0].get("t") == "DisplayMath"
                out.append(r"\[" + c[1] + r"\]" if display else "$" + c[1] + "$")
            elif t == "Link": out.append(self.inline(c[1]))
            else: out.append(write_nodes([{"t":"Plain", "c":[node]}]))
        return "".join(out)

    def blocks(self, nodes: list) -> str:
        out = []
        for node in nodes:
            t, c = node["t"], node.get("c")
            if t == "Div":
                classes, a = attrs(node)
                if "web-only" in classes: continue
                if "web" in classes or "pdf-only" in classes: out.append(self.blocks(c[1])); continue
                if any(k in self.components for k in classes): out.append(self.component(node)); continue
            if t in {"Para", "Plain"}: out.append(self.inline(c) + ("\n\n" if t == "Para" else ""))
            elif t == "RawBlock": out.append(c[1] if c[0] in {"latex", "tex"} else "")
            elif t == "CodeBlock" and ("tikz" in c[0][1] or "latex" in c[0][1]): out.append(c[1])
            else: out.append("\n\n" + write_nodes([node], "latex") + "\n\n")
        return "".join(out)

    def component(self, node: dict, inline=False) -> str:
        classes, a = attrs(node)
        name = next(k for k in classes if k in self.components)
        spec = self.components[name]
        if "variants" in spec:
            variant = a.get("layout", a.get("kind", "default"))
            if variant not in spec["variants"]:
                raise ComponentError(f"Unknown {name} layout: {variant}")
            spec = {**spec, **spec["variants"][variant]}
        values = {**spec.get("defaults", {}), **a}
        if spec.get("slots"):
            for slot in spec["slots"]:
                matches = [n for n in node["c"][1] if n.get("t") == "Div" and slot["class"] in attrs(n)[0]]
                selected = matches[slot.get("index", 0)] if len(matches) > slot.get("index", 0) else None
                value = ""
                if selected:
                    mode = slot.get("mode", "inline")
                    if mode == "attribute":
                        value = attrs(selected)[1].get(slot["field"], "")
                        value = self.inline([{"t":"Str", "c":value}])
                        for source, target in slot.get("replace", {}).items():
                            value = value.replace(source, target)
                    elif mode == "image":
                        value = self.blocks(selected["c"][1])
                    elif mode == "blocks":
                        value = self.blocks(selected["c"][1])
                    else:
                        value = " ".join(self.inline(n["c"]) for n in selected["c"][1] if n.get("t") in {"Para", "Plain"})
                if value:
                    value = slot.get("before", "") + value + slot.get("after", "")
                values[slot["key"]] = value
            values["content"] = ""
        else:
            values["content"] = self.inline(node["c"][1]) if inline else self.blocks(node["c"][1])
        for key, token_name in spec.get("tokens", {}).items():
            values[key] = self.tokens.get(token_name, {}).get(values.get(key, ""), values.get(key, ""))
        for key, fmt in spec.get("fields", {}).items():
            value = values.get(key, "")
            values[key + "_field"] = Template(fmt).safe_substitute({**values, "value": value}) if str(value) else ""
        for key, mapping in spec.get("choices", {}).items():
            values[key + "_choice"] = mapping.get(str(values.get(key, "")), "")
        for key, sequence in spec.get("join", {}).items():
            values[key] = ",".join(f"{k}={values[k]}" for k in sequence if str(values.get(k, "")))
        style = []
        for key in a:
            rule = spec.get("style", {}).get(key)
            if rule:
                value = values.get(key, "")
                if isinstance(rule, dict):
                    style.append(rule.get(str(value), ""))
                else:
                    style.append(Template(rule).safe_substitute({**values, "value": value}))
        values["style"] = "".join(style)
        template = spec.get("latex", "${content}")
        rendered = Template(template).safe_substitute(values)
        # A TeX control word needs a delimiter before an interpolated letter.
        rendered = re.sub(r"(\\(?:selectfont|bfseries|mdseries|ttfamily))(?=[A-Za-z0-9])", r"\1 ", rendered)
        return rendered


def latex_document(document: dict, config: dict) -> dict:
    renderer = LatexRenderer(config)
    def walk(node):
        if isinstance(node, list): return [walk(x) for x in node]
        if not isinstance(node, dict): return node
        if node.get("t") == "Span":
            classes, a = attrs(node)
            if any(k in renderer.components for k in classes):
                return {"t":"RawInline", "c":["latex", renderer.component(node, inline=True)]}
        if node.get("t") == "Div":
            classes, a = attrs(node)
            if "web-only" in classes: return {"t":"Null"}
            if "web" in classes or "pdf-only" in classes:
                return {"t":"Div", "c":[["", [], []], walk(node["c"][1])]}
            if any(k in renderer.components for k in classes):
                return {"t":"RawBlock", "c":["latex", renderer.component(node)]}
        return {key: walk(value) for key, value in node.items()}
    return walk(document)


def prepare_markdown(text: str, theme: str | Path) -> str:
    """Only opt-in sources are rewritten; legacy PDF documents stay untouched."""
    config = load_theme(theme)
    names = ["web", "pdf-only", "web-only", *config.get("components", {})]
    pattern = re.compile(r"(?:\{[^\n}]*\.|:::+\s+)(?:" + "|".join(map(re.escape, names)) + r")(?![\w-])")
    if not pattern.search(_without_code(text)):
        return text
    doc = latex_document(pandoc_json(text), config)
    result = subprocess.run(["pandoc", "-f", "json", "-t", "markdown+raw_attribute", "--wrap=none"], input=json.dumps(doc), text=True, capture_output=True)
    if result.returncode: raise ComponentError(result.stderr)
    return result.stdout


def _without_code(text: str) -> str:
    """Markdown with fenced code blocks and inline code removed (for triggers)."""
    lines, fence = [], None
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}(`{3,}|~{3,})", line)
        if fence is None and match:
            fence = match[1]
            continue
        if fence is not None:
            if re.match(r"^\s{0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$", line):
                fence = None
            continue
        lines.append(re.sub(r"`+[^`]*`+", "", line))
    return "\n".join(lines)
