import pytest
from utils.fingerprint import fingerprint

#=====================================================================#
#============================ Fingerprint ==============================#

baseParts = ["Civil Rights Board", "2026-12-02T17:00:00Z"]
baseCode = "b9ca1f5903c5d9c3"  # baseParts' code, worked out once and fixed here

class TestFingerprint:
    # Known parts always give the same code, so codes WordPress stored still match after a restart or a code change
    def test_known_code(self):
        assert fingerprint(baseParts) == baseCode

    # Changing any one part gives a new code, so every edit is noticed: (changed parts)
    @pytest.mark.parametrize("changed", [
        ["Civil Rights Board.", "2026-12-02T17:00:00Z"],  # One character added
        ["Civil Rights Board", "2026-12-02T18:00:00Z"],   # Later start
    ])
    def test_changed_part_new_code(self, changed):
        assert fingerprint(changed) != fingerprint(baseParts)

    # Swapped parts give a new code, so two values trading places isn't missed
    def test_order_matters(self):
        assert fingerprint(["2026-12-02T17:00:00Z", "Civil Rights Board"]) != fingerprint(baseParts)

    # Text moved from one part to the next gives a new code, so the join never blurs two parts into one
    def test_parts_kept_apart(self):
        assert fingerprint(["ab", "c"]) != fingerprint(["a", "bc"])

    # A missing part counts as empty text, so a meeting with no location still gets a code
    def test_none_is_empty(self):
        assert fingerprint(["Civil Rights Board", None]) == fingerprint(["Civil Rights Board", ""])

    # The code is always 16 characters
    @pytest.mark.parametrize("parts", [[], [""], ["x" * 1000]])
    def test_fixed_length(self, parts):
        assert len(fingerprint(parts)) == 16

#=====================================================================#
