from core.report import ProcessingReport, ReportRow


def test_counts_extracted_flagged_and_uncertain_separately():
    report = ProcessingReport(rows=[
        ReportRow(flagged=False, uncertain=False),
        ReportRow(flagged=True, uncertain=False),
        ReportRow(flagged=False, uncertain=True),
    ])
    assert report.rows_extracted == 3
    assert report.rows_flagged == 1
    assert report.rows_uncertain == 1


def test_same_row_can_be_both_flagged_and_uncertain():
    report = ProcessingReport(rows=[
        ReportRow(flagged=True, uncertain=True),
        ReportRow(flagged=False, uncertain=False),
    ])
    assert report.rows_extracted == 2
    assert report.rows_flagged == 1
    assert report.rows_uncertain == 1


def test_empty_report_counts_are_zero():
    report = ProcessingReport(rows=[])
    assert report.rows_extracted == 0
    assert report.rows_flagged == 0
    assert report.rows_uncertain == 0
