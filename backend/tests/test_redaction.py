import pytest

from app.services.redaction import redact, restore, restore_stream


@pytest.mark.parametrize("secret", [
    "9876543210", "98765 43210", "+91-9876543210", "९८७६५४३२१०",
    "ramesh@example.com", "1234 5678 9012",
])
def test_redacts(secret):
    (out,), mapping = redact([f"contact {secret} today"])
    assert secret not in out and restore(out, mapping) == f"contact {secret} today"


@pytest.mark.parametrize("secret,text", [
    ("P/123456/01/2026", "Policy number P/123456/01/2026"),
    ("MH88231", "claim no: MH88231"),
    ("Sunita Patil", "Smt. Sunita Patil was admitted"),
])
def test_redacts_labelled_ids_and_titled_names(secret, text):
    (out,), mapping = redact([text])
    assert secret not in out and restore(out, mapping) == text


def test_known_names_any_case():
    (out,), _ = redact(["ASHA rao and Asha Rao"], names=["Asha Rao"])
    assert "rao" not in out.lower()


def test_blank_known_name_is_ignored():
    assert redact(["all well"], names=["", "  "]) == (["all well"], {})


def test_overlapping_matches_leave_no_remainder():
    (out,), _ = redact(["Smt. Sunita Patil called"], names=["Sunita"])
    assert out == "Smt. <NAME_1> called"


def test_mapping_is_shared_across_texts():
    out, mapping = redact(["call 9876543210", "9876543210 or 9123456780"])
    assert out == ["call <PHONE_1>", "<PHONE_1> or <PHONE_2>"]
    assert mapping == {"<PHONE_1>": "9876543210", "<PHONE_2>": "9123456780"}


@pytest.mark.parametrize("keep", ["17-12-2026", "₹1,50,000", "Rs 100000", "rule 11-M", "within 24 hours", "call 112"])
def test_keeps(keep):
    assert redact([keep])[0] == [keep]


async def _stream(chunks, mapping):
    async def source():
        for chunk in chunks:
            yield chunk

    return [part async for part in restore_stream(source(), mapping)]


async def test_restore_stream_split_placeholder():
    mapping = {"<PHONE_1>": "9876543210"}
    out = await _stream(["call <PHO", "NE_1", "> now"], mapping)
    assert "".join(out) == "call 9876543210 now"


async def test_restore_stream_does_not_hold_a_plain_less_than():
    out = await _stream(["stay < 24 hours", " and <"], {})
    assert out == ["stay < 24 hours", " and ", "<"]
