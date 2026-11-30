from mverify.core.synopsys_coverage import parse_urg_report, compare_coverage


def test_parse_urg_text_summary(tmp_path):
    report = tmp_path / "summary.txt"
    report.write_text("""URG Coverage Summary
Line Coverage: 80.0% (80/100)
Branch Coverage: 50.0% (5/10)
Toggle Coverage: 25.0% (10/40)
Uncovered: pcie_data_link.state[3] transition
""")
    parsed = parse_urg_report(report)
    assert parsed["parse_status"] == "parsed"
    assert parsed["metrics"]["line"]["percent"] == 80.0
    assert parsed["metrics"]["branch"]["covered"] == 5
    assert parsed["objects"] and parsed["coverage_is_protocol_compliance"] is False


def test_parse_urg_json_metrics(tmp_path):
    report = tmp_path / "urg.json"
    report.write_text('{"coverage":{"line":{"percent":91.5,"covered":183,"total":200},"fsm":{"percent":50}}}')
    parsed = parse_urg_report(report)
    assert parsed["metrics"]["line"]["percent"] == 91.5
    assert parsed["metrics"]["fsm"]["percent"] == 50.0


def test_unknown_report_is_not_fabricated(tmp_path):
    report = tmp_path / "unknown.txt"
    report.write_text("This is an unrelated log with no coverage data")
    parsed = parse_urg_report(report)
    assert parsed["parse_status"] == "unsupported_or_unrecognized"
    assert parsed["metrics"] == {}
    assert parsed["warnings"]


def test_compare_coverage():
    result = compare_coverage({"metrics":{"line":{"percent":60}}}, {"metrics":{"line":{"percent":75}}})
    assert result["metrics"]["line"]["delta_percentage_points"] == 15
