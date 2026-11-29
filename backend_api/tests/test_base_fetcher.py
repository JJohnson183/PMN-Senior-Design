import pytest
from fetchers.base_fetcher import Fetcher

#=====================================================================#
#============================ Fake fetchers ==============================#

# A fetcher whose site crashes partway through reading, the way a changed site or a bug would
class CrashingFetcher(Fetcher):
    def fetch(self, url: str) -> list:
        raise KeyError("eventName")

    def make_id(self, entry: dict) -> str:
        return "id"

    def make_version(self, entry: dict) -> str:
        return "version"

# A fetcher that forgot to write make_version
class IncompleteFetcher(Fetcher):
    def fetch(self, url: str) -> list:
        return []

    def make_id(self, entry: dict) -> str:
        return "id"

#=====================================================================#
#============================ Fetcher ==============================#

class TestFetcher:
    # A crash while reading gives None, so the site counts as failed instead of stopping the run
    def test_crash_gives_none(self):
        assert CrashingFetcher().safe_fetch("https://example.gov") is None

    # A fetcher missing a method can't be created, so a site with no meetings can't hide the gap
    def test_missing_method_fails_on_create(self):
        with pytest.raises(TypeError):
            IncompleteFetcher()
