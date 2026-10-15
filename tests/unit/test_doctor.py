import json


def test_doctor_reports_a_ready_toolchain(runner, cli_app):
    result = runner.invoke(cli_app, ["doctor", "--json"])
    report = json.loads(result.stdout)
    assert result.exit_code == 0, result.stdout
    assert report["ok"] and {check["name"] for check in report["required"]} >= {"pandoc", "xelatex", "latexmk"}
