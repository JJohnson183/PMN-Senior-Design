import datetime
from dataclasses import dataclass


#=============================== Site ===============================#
# One site to read, as the caller sends it
# The committee is only given for plain pages, where each page is one board
@dataclass
class Site:
    url: str
    municipality: str
    committee: str | None = None

#============================= Location =============================#
# Where a meeting is held, split into parts (None means not given)
@dataclass
class Location:
    street: str | None = None   # "241 W. South Street"
    venue: str | None = None    # "City Commission Chambers", "Room 207A", "VIRTUAL ZOOM MEETING"
    city: str | None = None
    state: str | None = None    # Two letter abbreviations like "MI"
    zip: str | None = None

#============================= Meeting ==============================#
# One meeting's info (None means not found yet)
# Location, time and summary are often filled in later from its PDF
@dataclass(kw_only=True)  # Fields must be named when making one, so they can sit in any order
class Meeting:
    id: str | None = None       # Same on every run for the same meeting, set by its fetcher
    version: str | None = None  # Changes when the meeting or its agenda file changes, set by its fetcher
    municipality: str | None = None
    committee: str | None = None

    title: str
    date: datetime.date | None
    location: Location | None = None
    time: datetime.time | None = None
    summary: str | None = None

    pdf_links: list[str]
    agenda_packet_url: str | None = None  # The page a reader opens to see the agenda, None until one is posted

    # True if the meeting has at least one PDF link
    def has_pdfs(self) -> bool:
        return len(self.pdf_links) > 0
