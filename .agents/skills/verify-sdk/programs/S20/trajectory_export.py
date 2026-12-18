"""Verify the trajectory export entry point with a synthetic local journal."""

import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from openhands.sdk.trajectory.journal import JournalWriter, Row


workspace = Path.cwd()
conversation_id = uuid4().hex
spool = workspace / "spool"
writer = JournalWriter(
    spool, conversation_id, {"scenario": "synthetic-order"}, resumed=False
)
writer.submit(Row("event", {"word": "first", "number": 13}))
writer.submit(Row("event", {"word": "second", "number": 29}))
writer.close({"reason": "completed"})
(journal,) = (spool / conversation_id).glob("*.sqlite3")
original = journal.read_bytes()
command = [sys.executable, "-m", "openhands.sdk.trajectory", "export"]
stdout = subprocess.run(
    [*command, str(journal)], capture_output=True, check=True
).stdout
output = workspace / "export.ndjson"
subprocess.run([*command, str(journal), "--output", str(output)], check=True)
missing = subprocess.run(
    [*command, str(workspace / "missing.sqlite3")], capture_output=True
)
rows = [json.loads(line) for line in stdout.splitlines()]
assert stdout.endswith(b"\n")
assert output.read_bytes() == stdout
assert [row["seq"] for row in rows] == [1, 2, 3, 4], rows
assert [row["kind"] for row in rows] == [
    "capture_start",
    "event",
    "event",
    "capture_end",
]
assert [row["data"] for row in rows[1:3]] == [
    {"word": "first", "number": 13},
    {"word": "second", "number": 29},
]
assert (
    missing.returncode == 2
    and b"No journal at" in missing.stderr
    and not missing.stdout
)
assert journal.read_bytes() == original
print(
    json.dumps(
        {
            "entry": "python -m openhands.sdk.trajectory export",
            "sequence": [row["seq"] for row in rows],
            "kinds": [row["kind"] for row in rows],
            "event_data": [row["data"] for row in rows[1:3]],
            "output_matches_stdout": True,
            "missing_input_exit": missing.returncode,
            "journal_unchanged": True,
        }
    )
)
