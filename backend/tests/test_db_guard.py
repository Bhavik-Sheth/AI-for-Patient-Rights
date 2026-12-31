import pytest

from conftest import check_test_db_name


@pytest.mark.parametrize("name", ["nyayaswasth_test", "nyayaswasth_test_t2"])
def test_guard_accepts_test_database_names(name):
    assert check_test_db_name(name) == name


@pytest.mark.parametrize(
    "name",
    [
        "nyayaswasth",
        "nyayaswasth --test",
        "nyayaswasth/*test*/",
        "nyayaswasth;test",
        "nyayaswasth_latest",
        "nyayaswasth_TEST",
        "nyayaswasth_test\n",
        "",
    ],
)
def test_guard_rejects_other_names(name):
    with pytest.raises(RuntimeError):
        check_test_db_name(name)
