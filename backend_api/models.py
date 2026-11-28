import datetime
from dataclasses import dataclass


#============================= Meeting ==============================#
# One meeting's info (None means not found yet)
# Location, time and summary are often filled in later from its PDF
@dataclass
class Meeting:
    title: str
    date: datetime.date | None
    pdf_links: list[str]
    location: str | None = None
    time: datetime.time | None = None
    summary: str | None = None

    # True if the meeting has at least one PDF link
    def has_pdfs(self) -> bool:
        return len(self.pdf_links) > 0
