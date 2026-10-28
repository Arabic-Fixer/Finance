from types import SimpleNamespace
from pathlib import Path

import scripts.check_samples as check_samples
from core.extraction import extract_bank_statement


LAYOUT_B_FIXTURE = Path(__file__).parent / "fixtures" / "layout_b" / "statement_dec_jan.pdf"


def test_sample_checker_removes_content_outputs_after_run(tmp_path, monkeypatch, capsys):
    sample_dir = tmp_path / "sample-inputs"
    sample_dir.mkdir()
    (sample_dir / "synthetic.pdf").write_bytes(b"invented placeholder")
    persistent_output = tmp_path / "persistent-output"
    report = SimpleNamespace(rows_extracted=1, rows_flagged=0, rows_uncertain=0)
    transaction = SimpleNamespace(
        date="2026-01-01",
        description="SYNTHETIC_PRIVATE_DESCRIPTION",
        debit=None,
        credit=None,
        amount=None,
        balance=None,
    )
    result = SimpleNamespace(
        status="accepted",
        transactions=[transaction],
        report=report,
        warnings=[],
        sequence_check=None,
        forward_line_check=None,
        balance_check=None,
        opening_balance=None,
        closing_balance=None,
    )
    monkeypatch.setattr(check_samples, "SAMPLES", sample_dir)
    monkeypatch.setattr(check_samples, "extract_bank_statement", lambda _path: result)
    monkeypatch.setattr(check_samples, "detected_column_order", lambda _path: "synthetic")
    monkeypatch.setattr(check_samples.tempfile, "tempdir", str(tmp_path))

    check_samples.main()

    assert not persistent_output.exists()
    assert not list(tmp_path.glob("ai-privacy-check-samples-*"))
    assert "SYNTHETIC_PRIVATE_DESCRIPTION" not in capsys.readouterr().out


def test_ambiguous_amount_source_text_is_retained_for_review():
    result = extract_bank_statement(LAYOUT_B_FIXTURE)

    assert result.transactions[2].amount is None
    assert result.transactions[2].raw_amounts == (("amount", "1.14"),)
