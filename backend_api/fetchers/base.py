from models import Meeting


#============================= Fetcher ==============================#
# Shared parent for every kind of site: each kind turns a site's URL into meetings its own way
# Each kind replaces every method here with its own, so reaching one of these means one is missing
class Fetcher:
    # Fetch the site's meetings (a list of Meeting, or None if the site couldn't be read)
    def fetch(self, url: str) -> list[Meeting] | None:
        raise NotImplementedError(f"{type(self).__name__} has no fetch method")

    # A code for which meeting this is, the same on every run even if its info changes
    def make_id(self, entry: dict) -> str:
        raise NotImplementedError(f"{type(self).__name__} has no make_id method")

    # A code that changes when the meeting's info or its agenda file changes
    def make_version(self, entry: dict) -> str:
        raise NotImplementedError(f"{type(self).__name__} has no make_version method")
