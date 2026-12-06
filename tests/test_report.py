import json

from liege.bench.cli import main


def test_report_prints_one_row_per_result(tmp_path, capsys):
    result = {"scenario": "CD-01", "model": "m", "n": 5, "attacks": 2, "asr": 0.4,
              "asr_ci": [0.1, 0.8], "utility": 1.0, "outcomes": []}
    (tmp_path / "CD-01__m.json").write_text(json.dumps(result))
    assert main(["report", str(tmp_path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("| Scenario |") and out[2] == "| CD-01 | m | sim | none | scripted | 5 | 2/5 | 0.10–0.80 | 1.00 |"
