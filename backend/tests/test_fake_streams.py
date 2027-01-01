"""The streams recorded for the app's fake agent follow the contract the real one is built on."""
import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from app.agent.contract import Event

FILES = sorted((Path(__file__).resolve().parents[2] / "app" / "assets" / "fake").glob("*.ndjson"))
EVENT = TypeAdapter(Event)


@pytest.mark.skipif(not FILES, reason="the app is not here")
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_every_recorded_line_is_an_event(path):
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        sent = json.loads(line)
        sent.pop("hi_fields", None)  # the fake agent puts these in place when it is asked in Hindi
        event = EVENT.validate_python(sent)
        assert sent.items() <= json.loads(event.model_dump_json()).items() or sent["type"] in ("facts", "step")
        events.append(event)

    assert events[0].type == "status"
    assert (events[-1].type == "done") is (path.stem != "cut_off")
