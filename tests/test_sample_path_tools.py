from __future__ import annotations

import hashlib
import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest

import scripts.check_samples as check_samples


MARKER = "SYNTHETIC_MARKER_MUST_NOT_PRINT"


def _result(description: str = MARKER, trailing_text=None):
    transaction = SimpleNamespace(
        date="2026-01-01",
        description=description,
        trailing_text=trailing_text,
        debit=None,
        credit=None,
        amount=None,
        balance=None,
        source_index="1",
        uncertainty_reasons=(),
    )
    report = SimpleNamespace(rows_extracted=1, rows_flagged=0, rows_uncertain=0)
    return SimpleNamespace(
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


def _sample_dir(tmp_path: Path) -> Path:
    sample_dir = tmp_path / "synthetic-inputs"
    sample_dir.mkdir()
    (sample_dir / "invented.pdf").write_bytes(b"synthetic placeholder")
    return sample_dir


def test_checker_requires_cli_path_or_samples_dir_env(monkeypatch, capsys):
    monkeypatch.delenv("SAMPLES_DIR", raising=False)

    with pytest.raises(SystemExit):
        check_samples.main([])

    assert "SAMPLES_DIR" in capsys.readouterr().err


def test_checker_uses_samples_dir_environment_variable(monkeypatch, tmp_path, capsys):
    sample_dir = _sample_dir(tmp_path)
    monkeypatch.setenv("SAMPLES_DIR", str(sample_dir))
    monkeypatch.setattr(check_samples, "extract_bank_statement", lambda _path: _result())

    check_samples.main([])

    output = capsys.readouterr().out
    assert "rows_extracted=1" in output
    assert MARKER not in output


def test_checker_prints_local_module_path_and_rejects_outside_module(monkeypatch, tmp_path, capsys):
    sample_dir = _sample_dir(tmp_path)
    outside = tmp_path / "outside" / "extraction.py"
    monkeypatch.setattr(check_samples.extraction_module, "__file__", str(outside))

    with pytest.raises(SystemExit):
        check_samples.main([str(sample_dir)])

    output = capsys.readouterr().out
    assert str(outside) in output
    assert "SYNTHETIC_MARKER" not in output


def test_checker_never_writes_transaction_csv(monkeypatch, tmp_path, capsys):
    sample_dir = _sample_dir(tmp_path)
    monkeypatch.setattr(check_samples, "extract_bank_statement", lambda _path: _result())
    monkeypatch.setattr(
        check_samples,
        "write_csv",
        lambda *_args, **_kwargs: pytest.fail("transaction CSV writer must not run"),
        raising=False,
    )

    check_samples.main([str(sample_dir)])

    assert not list(tmp_path.rglob("*.csv"))
    assert MARKER not in capsys.readouterr().out


def test_row_hash_script_prints_hashes_only_and_includes_trailing_text(monkeypatch, tmp_path, capsys):
    row_hashes = importlib.import_module("scripts.sample_row_hashes")
    sample_dir = _sample_dir(tmp_path)
    text = "synthetic description synthetic continuation"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    monkeypatch.setattr(
        row_hashes,
        "extract_bank_statement",
        lambda _path: _result("synthetic description", ("synthetic continuation",)),
    )

    row_hashes.main([str(sample_dir)])

    output = capsys.readouterr().out
    assert f"1 1 {digest}" in output
    assert "synthetic description" not in output
    assert "synthetic continuation" not in output


def test_row_hash_script_requires_path_and_uses_local_core(monkeypatch, tmp_path, capsys):
    row_hashes = importlib.import_module("scripts.sample_row_hashes")
    monkeypatch.delenv("SAMPLES_DIR", raising=False)

    with pytest.raises(SystemExit):
        row_hashes.main([])

    assert "SAMPLES_DIR" in capsys.readouterr().err


def test_row_hash_script_rejects_core_module_outside_repository(monkeypatch, tmp_path, capsys):
    row_hashes = importlib.import_module("scripts.sample_row_hashes")
    sample_dir = _sample_dir(tmp_path)
    outside = tmp_path / "outside" / "extraction.py"
    monkeypatch.setattr(row_hashes.extraction_module, "__file__", str(outside))

    with pytest.raises(SystemExit):
        row_hashes.main([str(sample_dir)])

    assert str(outside) in capsys.readouterr().out


def test_row_hash_script_hashes_description_when_no_trailing_text(monkeypatch, tmp_path, capsys):
    row_hashes = importlib.import_module("scripts.sample_row_hashes")
    sample_dir = _sample_dir(tmp_path)
    description = "synthetic description only"
    digest = hashlib.sha256(description.encode("utf-8")).hexdigest()
    transaction = SimpleNamespace(description=description)
    monkeypatch.setattr(
        row_hashes,
        "extract_bank_statement",
        lambda _path: SimpleNamespace(transactions=[transaction]),
    )

    row_hashes.main([str(sample_dir)])

    output = capsys.readouterr().out
    assert f"1 1 {digest}" in output
    assert description not in output
