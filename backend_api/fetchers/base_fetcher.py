from models import Meeting
from abc import ABC, abstractmethod


#============================= Fetcher ==============================#
# Shared parent for every kind of site: each kind turns a site's URL into meetings its own way
class Fetcher(ABC):
    # Try to fetch the site's meetings, returning None if the site can't be read (e.g. changed or down)
    def safe_fetch(self, url: str) -> list[Meeting] | None:
        try:
            return self.fetch(url)
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None

    # Fetch the site's meetings
    @abstractmethod
    def fetch(self, url: str) -> list[Meeting]:
        pass

    # A code for which meeting this is, the same on every run even if its info changes
    @abstractmethod
    def make_id(self, entry: dict) -> str:
        pass

    # A code that changes when the meeting's info or its agenda file changes
    @abstractmethod
    def make_version(self, entry: dict) -> str:
        pass
