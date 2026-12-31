import pytest

from app.services.ingestion.chunker import HierarchicalChunker
from app.services.ingestion.orchestrator import ingestion_orchestrator

window = HierarchicalChunker()._sliding_window


@pytest.fixture
def small_windows(monkeypatch):
    monkeypatch.setattr(HierarchicalChunker, "WINDOW_WORDS", 10)
    monkeypatch.setattr(HierarchicalChunker, "OVERLAP_WORDS", 2)


@pytest.mark.parametrize("word", [
    "Dr.", "Mr.", "Mrs.", "Ms.", "Smt.", "No.", "Rs.", "Ltd.", "viz.", "vs.",
    "A.", "(Dr.", "A.S.", "Dr.A.",
])
def test_an_abbreviation_does_not_end_a_sentence(small_windows, word):
    text = f"a b c d e f g {word} Gadkari j k l m n"
    assert window(text)[0] == f"a b c d e f g {word} Gadkari j"


@pytest.mark.parametrize("word", ["done.", "done!", "done?", "11.", "MRI."])
def test_a_full_stop_still_ends_a_sentence(small_windows, word):
    text = f"a b c d e f g {word} The i j k l m n"
    assert window(text)[0] == f"a b c d e f g {word}"


def starts_of(windows, words):
    """Where each window begins, checking that it is an unbroken run of the words."""
    starts = [words.index(w.split()[0]) for w in windows]
    for start, text in zip(starts, windows):
        assert text.split() == words[start:start + len(text.split())]
    return starts


def test_a_break_near_the_start_of_a_window_does_not_make_it_crawl():
    words = [f"w{i}" for i in range(1500)]
    words[4] += "."

    starts = starts_of(window(" ".join(words)), words)

    assert min(after - before for before, after in zip(starts, starts[1:])) >= 150


@pytest.mark.parametrize("sentence_length", [1, 37, 170, 230, 401, 5000])
def test_every_word_is_kept_and_neighbours_overlap_by_at_most_50(sentence_length):
    words = [f"w{i}." if i % sentence_length == 0 else f"w{i}" for i in range(2000)]

    windows = window(" ".join(words))

    starts = starts_of(windows, words)
    ends = [start + len(text.split()) for start, text in zip(starts, windows)]
    assert starts[0] == 0 and ends[-1] == len(words)
    assert all(0 <= end - start <= 50 for end, start in zip(ends, starts[1:]))
    assert all(len(text.split()) <= 400 for text in windows)


@pytest.mark.parametrize("name", ["Dr. Mrs. Sunita Patil", "Dr. A. S. Gadkari", "Dr.A.S. Gadkari", "Dr. Rao."])
def test_the_masked_copy_is_cut_like_the_original(small_windows, name):
    # Passages are embedded from a masked copy, so its windows must match the stored ones
    text = f"a b c d e {name} f g h i j k l m n o p"

    [masked] = ingestion_orchestrator._mask_sections([{"heading": None, "text": text}])

    assert masked["text"] != text
    assert [len(w.split()) for w in window(masked["text"])] == [len(w.split()) for w in window(text)]
