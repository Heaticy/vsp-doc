import json
from importlib import resources


def test_doctor_reports_a_ready_toolchain(runner, cli_app):
    result = runner.invoke(cli_app, ["doctor", "--json"])
    report = json.loads(result.stdout)
    assert result.exit_code == 0, result.stdout
    required = {check["name"] for check in report["required"]}
    optional = {check["name"] for check in report["optional"]}
    assert report["ok"]
    assert {"pandoc", "xelatex", "latexmk", "tabularray", "ctexbeamer", "listings", "multicol"} <= required
    assert {"pdftocairo", "mutool"} <= optional


def test_vendored_katex_and_trimmed_reveal_assets_exist():
    web_root = resources.files("hypodoc").joinpath("resources", "web")
    assert web_root.joinpath("katex", "katex.min.js").is_file()
    assert web_root.joinpath("katex", "katex.min.css").is_file()
    assert web_root.joinpath("katex", "contrib", "auto-render.min.js").is_file()
    assert web_root.joinpath("katex", "LICENSE").is_file()
    assert web_root.joinpath("reveal", "reveal.js").is_file()
    assert web_root.joinpath("reveal", "reveal.css").is_file()
    assert not web_root.joinpath("reveal", "theme").is_dir()
