from datetime import date, time


#============================= Meeting ==============================#
# One meeting's info (None means not found yet)
class Meeting:
    # Store the meeting's info (location, time and summary are often filled in later from its PDF)
    def __init__(self, title: str, date: date | None, pdf_links: list[str],
                 location: str | None = None, time: time | None = None, summary: str | None = None) -> None:
        self.title = title
        self.date = date
        self.pdf_links = pdf_links
        self.location = location
        self.time = time
        self.summary = summary

    # True if the meeting has at least one PDF link
    def has_pdfs(self) -> bool:
        return len(self.pdf_links) > 0
