import json
import re
import time

import pytest

from app.services.redaction import redact, restore, restore_stream


@pytest.mark.parametrize("secret,placeholder", [
    ("9876543210", "<PHONE_1>"), ("98765 43210", "<PHONE_1>"), ("+91-9876543210", "<PHONE_1>"),
    ("९८७६५४३२१०", "<PHONE_1>"), ("ramesh@example.com", "<EMAIL_1>"), ("1234 5678 9012", "<ID_1>"),
])
def test_redacts(secret, placeholder):
    (out,), mapping = redact([f"contact {secret} today"])
    assert out == f"contact {placeholder} today"
    assert restore(out, mapping) == f"contact {secret} today"


@pytest.mark.parametrize("secret,text", [
    ("P/123456/01/2026", "Policy number P/123456/01/2026"),
    ("MH88231", "claim no: MH88231"),
    ("Sunita Patil", "Smt. Sunita Patil was admitted"),
])
def test_redacts_labelled_ids_and_titled_names(secret, text):
    (out,), mapping = redact([text])
    assert list(mapping.values()) == [secret]
    assert out == text.replace(secret, next(iter(mapping))) and restore(out, mapping) == text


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


def _check(text, expected, names=()):
    (out,), mapping = redact([text], names=names)
    assert out == expected
    assert restore(out, mapping) == text


@pytest.mark.parametrize("text,expected", [
    ("९८७६५४३२१०वर कॉल करा", "<PHONE_1>वर कॉल करा"),
    ("9876543210ला फोन करा", "<PHONE_1>ला फोन करा"),
    ("1234 5678 9012आहे", "<ID_1>आहे"),
    ("ramesh@example.comला पाठवा", "<EMAIL_1>ला पाठवा"),
])
def test_attached_devanagari_suffix(text, expected):
    _check(text, expected)


def test_known_name_with_attached_suffix():
    _check("सुनीता पाटीलला दाखल केले", "<NAME_1>ला दाखल केले", names=["सुनीता पाटील"])


@pytest.mark.parametrize("text,expected", [
    ("Policy: P/123456/01/2026", "Policy: <ID_1>"),
    ("UHID: 445566", "UHID: <ID_1>"),
    ("UHID 445566", "UHID <ID_1>"),
    ("Claim # CLM-9921", "Claim # <ID_1>"),
    ("Policy No. MH 88231", "Policy No. <ID_1>"),
    ("पॉलिसी क्रमांक P/123456/01/2026", "पॉलिसी क्रमांक <ID_1>"),
    ("क्लेम नंबर: 445566", "क्लेम नंबर: <ID_1>"),
    ("पॉलिसी संख्या ४४५५६६", "पॉलिसी संख्या <ID_1>"),
    ("Claim: 20261234", "Claim: <ID_1>"),
    ("Claim: MH88231.", "Claim: <ID_1>."),
    ("क्लेम: MH 88231", "क्लेम: <ID_1>"),
    # "दिनांक" (date) starts like "दिन" (day) but is not a unit
    ("क्लेम: P/123456/01/2026 दिनांक 17-12-2026", "क्लेम: <ID_1> दिनांक 17-12-2026"),
    ("पॉलिसी: MH88231 दिनांक 01-04-2026", "पॉलिसी: <ID_1> दिनांक 01-04-2026"),
    ("क्लेम: 445566 दिनांक", "क्लेम: <ID_1> दिनांक"),
    ("Policy: 2026-27/123456", "Policy: <ID_1>"),
    # A unit or currency word after an ID starts the next fact, it does not make the ID a quantity
    ("Claim: P/123456/01/2026 Rs 50000", "Claim: <ID_1> Rs 50000"),
    ("Claim: P/123456/01/2026 Rs. 50,000", "Claim: <ID_1> Rs. 50,000"),
    ("Claim: 445566789 Days: 5", "Claim: <ID_1> Days: 5"),
    ("Claim: 445566789 Rs 50000", "Claim: <ID_1> Rs 50000"),
    ("क्लेम: P/123456/01/2026 रुपये 50000", "क्लेम: <ID_1> रुपये 50000"),
    ("क्लेम: MH88231 साल 2026", "क्लेम: <ID_1> साल 2026"),
])
def test_more_policy_and_id_forms(text, expected):
    _check(text, expected)


@pytest.mark.parametrize("keep", [
    "Claim: Rs 50000", "Claim: Rs.50000", "Claim: 1,50,000", "Policy: 17-12-2026", "Claim: on 5th May",
    "Claim: 30 days", "TPA: 15 days", "Claim: 24 hours", "Policy: 2 years waiting period",
    "Claim: 50000 rupees", "क्लेम: 50000", "Claim: 12.5 lakh", "Claim: 2026-12-17", "Claim: 5th May 2026",
    "Reasons for rejecting the claim:\n1. Pre-existing disease",
    # 6+ digits or a '/', but followed by a unit or currency word
    "Claim: 150000 rupees", "Claim: 5000000 rupees", "क्लेम: 150000 रुपये", "Claim: 5/12 months",
    "Claim: 50000/- only", "Claim:\n445566",
    # amounts, month-name dates, policy years and date ranges
    "Claim: 150000/-", "Claim: 45000.00", "TPA: 12500.50", "Claim: 17-Dec-2026",
    "Policy: 01-Jan-2026 to 31-Dec-2026", "Policy: 2026-27", "Policy: 2026-2027", "Policy: 01/04/2026-31/03/2027",
    # Devanagari units with attached suffixes
    "क्लेम: 150000 दिवसांत", "क्लेम: 150000 वर्षांसाठी", "पॉलिसी: 150000 दिनों", "क्लेम: 150000 रुपयांचा",
])
def test_labels_do_not_swallow_amounts_or_dates(keep):
    _check(keep, keep)


@pytest.mark.parametrize("text,expected", [
    ("policy HDFC12345678 was rejected", "policy <ID_1> was rejected"),
    ("my policy P/12345/01/2026 lapsed", "my policy <ID_1> lapsed"),
    ("policy 1234567890123 rejected", "policy <ID_1> rejected"),
    ("claim CLM-2026-88231 denied", "claim <ID_1> denied"),
    ("Policy HDFC-ERGO no. 2828100456", "Policy HDFC-ERGO no. <ID_1>"),
    ("Policy HDFC ERGO number is MH 88231", "Policy HDFC ERGO number is <ID_1>"),
    ("पॉलिसी HDFC12345678 नाकारली", "पॉलिसी <ID_1> नाकारली"),
    ("claim 12345678 Rs 50000", "claim <ID_1> Rs 50000"),
    ("policy 12345678CR99 lapsed", "policy <ID_1> lapsed"),
])
def test_ids_in_ordinary_wording(text, expected):
    _check(text, expected)


@pytest.mark.parametrize("keep", [
    "claim Rs 50000", "claim Rs.50000", "claim 1,50,000", "claim 50000 was cut", "claim 15000000 rupees",
    "claim 150000rupees", "claim 50000INR", "claim 15000000/- only", "claim 150000.00", "claim 17-12-2026",
    "policy 17-Dec-2026", "policy Dec-2026", "policy FY2026-27", "policy 2026-2027", "policy 01/04/2026-31/03/2027",
    "policy 2 years old", "claim 30 days late", "policy has no 30 day limit", "policy has no 24 month limit",
    "claim within 30 days", "क्लेम 15000000 रुपये",
])
def test_ordinary_wording_keeps_amounts_dates_and_units(keep):
    _check(keep, keep)


@pytest.mark.parametrize("phone", [
    "987-654-3210", "987 654 3210", "+91 987-654-3210", "022-26543210", "022 2654 3210", "0253-2345678",
    "02112-234567", "+91-22-26543210",
])
def test_more_phone_forms(phone):
    _check(f"contact {phone} today", "contact <PHONE_1> today")


@pytest.mark.parametrize("text,expected", [
    ("श्रीमती सुनीता पाटिल भर्ती थीं", "श्रीमती <NAME_1> भर्ती थीं"),
    ("श्री रमेश", "श्री <NAME_1>"),
    ("सौ. सुनीता पाटील", "सौ. <NAME_1>"),
    ("डॉ.मेहता", "डॉ.<NAME_1>"),
    ("कु. प्रिया जोशी आली", "कु. <NAME_1> आली"),
    ("सौ रुपये दिले", "सौ रुपये दिले"),
    ("डॉक्टर आले", "डॉक्टर आले"),
])
def test_devanagari_titled_names(text, expected):
    _check(text, expected)


@pytest.mark.parametrize("text,names", [
    ("Dr\nAsha Rao came", ["Asha Rao"]),
    ("Dr.\r\nAsha Rao came", ["Asha Rao"]),
    ("डॉ.\nमेहता", ["मेहता"]),
    # The line above ends in a word that is also a title
    ("MS\nDr. Anil Sharma", ["Anil Sharma"]),
    ("MS\nMr. Ramesh Patil", ["Ramesh Patil"]),
    ("MS\nDr\nAnil Sharma", ["Anil Sharma"]),
    ("श्री\nश्री रमेश पाटील", ["रमेश पाटील"]),
    # Two titles
    ("Dr. Mrs. Sunita Patil came", ["Sunita Patil"]),
    ("Dr. (Mrs.) Sunita Patil came", ["Sunita Patil"]),
    ("Dr.(Smt)Sunita Patil came", ["Sunita Patil"]),
    ("Dr (Mrs.)\nSunita Patil came", ["Sunita Patil"]),
    ("डॉ. (श्रीमती) सुनीता पाटील", ["सुनीता पाटील"]),
    ("Dr. Anil Sharma Dr. A. K. Rao", ["Anil Sharma", "A. K. Rao"]),
])
def test_names_after_a_line_break_or_two_titles(text, names):
    (out,), mapping = redact([text])
    assert [word for name in names for word in name.split() if word in out] == []
    assert restore(out, mapping) == text


@pytest.mark.parametrize("space", ["\xa0", "\u2009"])
@pytest.mark.parametrize("text,expected", [
    ("Seen by Dr.~Asha Rao today.", "Seen by Dr.~<NAME_1> today."),
    ("Mrs. Sunita~Patil", "Mrs. <NAME_1>"),
    ("Mrs.~Sunita~Patil", "Mrs.~<NAME_1>"),
    ("श्री~रमेश~पाटील", "श्री~<NAME_1>"),
])
def test_unusual_spaces_in_titled_names(text, expected, space):
    _check(text.replace("~", space), expected.replace("~", space))


@pytest.mark.parametrize("keep", [
    "Signed by the Dr.\n\nThe Hospital shall", "डॉ.\n\nरुग्णालय",
    "Medical Superintendent (MS) The Hospital", "(Seen by the Dr.) The Hospital",
])
def test_title_far_from_the_next_words(keep):
    _check(keep, keep)


@pytest.mark.parametrize("keep", ["Room 75000\n80000", "Bills:\n5000\n6000\n7000"])
def test_numbers_are_not_joined_across_lines(keep):
    _check(keep, keep)


# Form leaders and separator lines after a label must not make the patterns backtrack badly
@pytest.mark.parametrize("filler", [".", "-"])
@pytest.mark.parametrize("head,length", [("Claim: ", 4000), ("Claim: 1", 20000), ("claim no ", 20000), ("UHID ", 20000)])
def test_long_filler_runs_are_fast(head, length, filler):
    text = head + filler * length
    start = time.perf_counter()
    _check(text, text)
    assert time.perf_counter() - start < 1.5


@pytest.mark.parametrize("unit", [
    "a", "a.", "a@", "UHID-", "policyno-", "claim ", "claim a ", "claim a-", "claim:", "claim 1/", "Dr. ", "1-", "022-", "1 ",
])
def test_long_repeated_input_is_fast(unit):
    text = (unit * 40000)[:40000]
    start = time.perf_counter()
    redact([text])
    assert time.perf_counter() - start < 3


def test_known_name_parts():
    _check("Asha was admitted, Rao family", "<NAME_1> was admitted, <NAME_2> family", names=["Asha Rao"])


def test_short_name_parts_are_ignored():
    _check("Om and Li met Shah", "Om and Li met <NAME_1>", names=["Om Li Shah"])


def _crafted_names() -> dict[str, list[str]]:
    """What one request can hold: 22 names of 200 characters."""
    return {
        "many parts": [" ".join(f"{n:02}{chr(97 + part % 26)}{part}" for part in range(33)) for n in range(22)],
        "one letter": ["a " * 99 + chr(98 + n) for n in range(22)],
        "one long word": ["a" * (200 - n) for n in range(22)],
        "a shared start": [" ".join("a" * k for k in range(3, 19)) + chr(98 + n) for n in range(22)],
    }


@pytest.mark.parametrize("kind", _crafted_names())
@pytest.mark.parametrize("unit", ["a ", "aaa ", "a", "01b1 "])
def test_crafted_names_cannot_hold_up_the_server(kind, unit):
    text = (unit * 60_000)[:60_000]
    start = time.perf_counter()
    redact([text])
    without = time.perf_counter() - start

    start = time.perf_counter()
    redact([text], names=_crafted_names()[kind])

    assert time.perf_counter() - start < without + 0.5


def test_names_are_never_made_into_patterns(monkeypatch):
    def compiled(*args):
        raise AssertionError("a pattern was built from a request")

    monkeypatch.setattr(re, "compile", compiled)

    assert redact(["Is Asha Rao there?"], names=["Asha Rao", "(a+)+$"])[0] == ["Is <NAME_1> there?"]


def test_every_part_of_a_long_name_is_replaced():
    name = "Alpha Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliet"

    (whole, last), _ = redact([f"Is {name} there?", "Juliet left"], names=[name])

    assert (whole, last) == ("Is <NAME_1> there?", "<NAME_2> left")


@pytest.mark.parametrize("secret,text", [
    ("ABCDE1234F", "PAN is ABCDE1234F, thanks"),
    ("ABC1234567", "voter card ABC1234567"),
    ("12-3456-7890-1234", "ABHA 12-3456-7890-1234"),
    ("02225551234", "call 02225551234 please"),
    ("(022) 2555 1234", "call (022) 2555 1234 please"),
    ("25551234", "Phone: 25551234"),
    ("IP/2026/4471", "Admission no. IP/2026/4471 is his"),
    ("4471", "IPD No: 4471"),
    ("88231", "MRN 88231"),
    ("88231", "भर्ती क्रमांक 88231"),
    ("12/03/1961", "DOB: 12/03/1961"),
    ("12 March 1961", "He was born on 12 March 1961."),
    ("12/03/1961", "जन्म तारीख: 12/03/1961"),
    ("Flat 3, S. V. Road, Andheri West, Mumbai 400058", "Address: Flat 3, S. V. Road, Andheri West, Mumbai 400058\nBill 5000"),
    ("14 Made-up Lane, Pune", "We are residing at 14 Made-up Lane, Pune. They refused"),
    ("फ्लैट 3, गांधी मार्ग, पुणे", "पता: फ्लैट 3, गांधी मार्ग, पुणे। बिल बाकी है"),
    ("Ramesh Patil", "My father Ramesh Patil is being held"),
    ("Sunita", "patient Sunita was refused"),
    ("vikram patil", "my name is vikram patil and they refuse"),
    ("Vikram Patil", "Name: Vikram Patil"),
    ("रमेश पाटील", "मेरे पिता रमेश पाटील को रोक रखा है"),
    ("सुनीता पाटील", "मेरा नाम सुनीता पाटील है"),
    ("सुनील", "माझे नाव सुनील आहे"),
])
def test_details_typed_in_a_sentence_are_redacted(secret, text):
    for sent in (text, json.dumps({"message": text}, ensure_ascii=False)):
        (out,), mapping = redact([sent])
        assert secret not in out
        assert secret in mapping.values()
        assert restore(out, mapping) == sent


@pytest.mark.parametrize("keep", [
    "They will not let my father leave the hospital over an unpaid bill",
    "The doctor said my mother is fit to go home. The bill is Rs 84,000",
    "It happened on 30/12/2026 at 10:30",
    "The patient is still in ICU for 12 days",
    "No patient shall be detained. Patient Rights apply within 24 hours",
    "We asked them to address the complaint today",
    "the lives of those entrusted to his care depend on his skill",
    "मेरे पिता को अस्पताल ने बिल के लिए रोक रखा है",
    "मेरे पिता अस्पताल में हैं और बिल 84000 रुपये है",
    "अस्पताल का नाम पता नहीं है",
])
def test_what_the_model_needs_is_left_alone(keep):
    assert redact([keep]) == ([keep], {})


@pytest.mark.parametrize("unit", [
    "address: ", "name is ", "my father ", "मेरे पिता ", "नाम ", "phone 1 ", "born on ", "admission no ", "a.", "Aa ", "address: a. ", "1-",
])
def test_long_typed_details_are_fast(unit):
    start = time.perf_counter()
    redact([(unit * 60_000)[:60_000]])
    assert time.perf_counter() - start < 2


def test_title_does_not_swallow_currency():
    _check("Dr. Shah Rs 5000", "Dr. <NAME_1> Rs 5000")


# Text sent to the model inside a JSON string has its line breaks and tabs written as \n, \r and \t
def test_details_after_a_line_break_or_tab_inside_json_are_redacted():
    text = (
        "Call\n9876543210 today.\nAadhaar:\n1234 5678 9012\r\nPolicy no:\nAB123456\n"
        "Seen by Dr.\nSharma\n\tAsha\nRao"
    )

    [out], mapping = redact([json.dumps({"passage": text})], names=["Asha Rao"])

    for secret in ("9876543210", "1234 5678 9012", "AB123456", "Sharma", "Asha", "Rao"):
        assert secret not in out
    assert json.loads(restore(out, mapping)) is not None


def test_text_without_details_inside_json_is_unchanged():
    sent = json.dumps({"passage": "One\ntwo\tthree\r\nfour"})

    assert redact([sent])[0] == [sent]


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


@pytest.mark.parametrize("text,secret", [
    ("my policy number was HDFC12345678", "HDFC12345678"),
    ("claim number was CLM-2026-88231 and denied", "CLM-2026-88231"),
])
def test_ids_after_number_was(text, secret):
    (out,), _ = redact([text])
    assert secret not in out
