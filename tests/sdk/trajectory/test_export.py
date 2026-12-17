import json
import sqlite3
import subprocess
import sys
from uuid import uuid4

import pytest

from openhands.sdk.trajectory.__main__ import main
from openhands.sdk.trajectory.journal import Journal, JournalWriter, Row, iter_rows


@pytest.fixture
def journal(tmp_path):
    conversation_id = uuid4().hex
    writer = JournalWriter(tmp_path, conversation_id, {}, resumed=False)
    for word in ("one", "two"):
        writer.submit(Row("event", {"word": word}))
    writer.close()
    (path,) = (tmp_path / conversation_id).glob("*.sqlite3")
    return path


def test_export_preserves_local_row_order(journal, tmp_path, capsysbinary):
    expected = b"".join(row + b"\n" for row in iter_rows(journal))

    main(["export", str(journal), "-o", str(tmp_path / "rows.ndjson")])
    main(["export", str(journal)])

    assert expected.count(b"\n") == 4
    assert expected.index(b'"word":"one"') < expected.index(b'"word":"two"')
    assert (tmp_path / "rows.ndjson").read_bytes() == expected
    assert capsysbinary.readouterr().out == expected


def test_export_rejects_a_missing_journal(tmp_path):
    with pytest.raises(SystemExit) as exit_info:
        main(["export", str(tmp_path / "missing.sqlite3")])
    assert exit_info.value.code == 2


def test_writer_recovers_from_transient_write_error(tmp_path, monkeypatch):
    original = Journal.write
    failures = []

    def write(journal, rows):
        if not failures:
            failures.append(True)
            raise sqlite3.OperationalError("disk I/O error")
        original(journal, rows)

    monkeypatch.setattr(Journal, "write", write)
    cid = uuid4().hex
    writer = JournalWriter(tmp_path, cid, {}, resumed=False)
    writer.submit(Row("event", {"word": "example"}))
    writer.close()
    (path,) = (tmp_path / cid).glob("*.sqlite3")
    rows = [json.loads(row) for row in iter_rows(path)]
    assert failures and rows[-1]["kind"] == "capture_end"
    assert [row["data"]["word"] for row in rows if row["kind"] == "event"] == [
        "example"
    ]
    assert all(row["kind"] != "capture_gap" for row in rows)


def test_resume_preserves_committed_journal(tmp_path):
    cid = uuid4().hex
    first = JournalWriter(tmp_path, cid, {}, resumed=False)
    first.submit(Row("event", {"word": "first"}))
    first.close()
    (path,) = (tmp_path / cid).glob("*.sqlite3")
    original = list(iter_rows(path))
    resumed = JournalWriter(tmp_path, cid, {}, resumed=True)
    resumed.submit(Row("event", {"word": "second"}))
    resumed.close()
    assert list(iter_rows(path)) == original
    assert len(list((tmp_path / cid).glob("*.sqlite3"))) == 2


def test_writer_moves_to_new_journal_when_open_file_is_removed(tmp_path):
    import time

    cid = uuid4().hex
    writer = JournalWriter(tmp_path, cid, {}, resumed=False)
    try:
        writer.submit(Row("event", {"word": "first"}))
        deadline = time.monotonic() + 5
        while True:
            paths = list((tmp_path / cid).glob("*.sqlite3"))
            if paths:
                try:
                    if any(b'"word":"first"' in row for row in iter_rows(paths[0])):
                        break
                except sqlite3.OperationalError:
                    pass
            assert time.monotonic() < deadline
            time.sleep(0.01)
        paths[0].unlink()
        writer.submit(Row("event", {"word": "second"}))
    finally:
        writer.close()
    (replacement,) = (tmp_path / cid).glob("*.sqlite3")
    assert replacement != paths[0]
    recovered = [json.loads(row) for row in iter_rows(replacement)]
    assert any(row["kind"] == "capture_gap" for row in recovered)
    assert any(row["data"].get("word") == "second" for row in recovered)


@pytest.mark.parametrize("alias", ["original", "symlink", "hardlink"])
def test_cli_preserves_journal_when_output_refers_to_input(journal, tmp_path, alias):
    destination = journal
    if alias == "symlink":
        destination = tmp_path / "export-link"
        destination.symlink_to(journal)
    elif alias == "hardlink":
        destination = tmp_path / "export-hardlink"
        destination.hardlink_to(journal)

    original = journal.read_bytes()
    rows = list(iter_rows(journal))
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "openhands.sdk.trajectory",
            "export",
            str(journal),
            "-o",
            str(destination),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "different from the journal" in result.stderr
    assert journal.read_bytes() == original
    assert list(iter_rows(journal)) == rows
