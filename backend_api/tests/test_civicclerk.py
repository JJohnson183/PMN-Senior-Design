import pytest
import requests
from datetime import date, time
from fetchers import civicclerk
from fetchers.civicclerk import CivicClerkFetcher
from models import Location

#=====================================================================#
#============================ Fake API ==============================#

portalUrl = "https://kalamazoomi.portal.civicclerk.com"

# One event as CivicClerk's API sends it (its "Z" time is local time, not UTC)
sampleEvent = {
    "id": 2541,
    "eventName": "City Commission",
    "startDateTime": "2026-12-02T18:00:00Z",
    "publishedFiles": [],
    "eventLocation": {},
}

# A copy of sampleEvent with some fields changed
def make_event(**changes):
    event = dict(sampleEvent)
    event.update(changes)
    return event

# An event location where every part is blank unless given
def place(address1="", address2="", city="", state="", zipCode=""):
    return {"address1": address1, "address2": address2, "city": city, "state": state, "zipCode": zipCode}

# The download link the fetcher builds for a file
def file_link(fileId):
    return f"https://kalamazoomi.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId={fileId},plainText=false)"

# One reply from the fake API
class FakeResponse:
    def __init__(self, reply):
        self.reply = reply

    def raise_for_status(self):
        pass

    def json(self):
        return self.reply

# Stands in for the API: each call to get() hands back the next page, or raises it if it's an error
class FakeApi:
    def __init__(self, pages):
        self.pages = list(pages)

    def get(self, url, params=None, timeout=None):  # Takes and ignores the real call's arguments
        page = self.pages.pop(0)
        if isinstance(page, Exception):
            raise page

        # Link to a next page while more are left, like the real API
        nextLink = None
        if self.pages:
            nextLink = "next-page"
        return FakeResponse({"value": page, "@odata.nextLink": nextLink})

# Make requests.get use a FakeApi with these pages, for this test only
def use_fake_api(monkeypatch, *pages):
    monkeypatch.setattr(civicclerk.requests, "get", FakeApi(pages).get)

#=====================================================================#
#============================ Fetch ==============================#

# Address parts are split into street, venue and city, and no parts gives None so the PDF can fill it: (location, expected)
locationCases = [
    (place("241 W. South Street", city="Kalamazoo", state="MI", zipCode="49007"),
     Location(street="241 W. South Street", city="Kalamazoo", state="MI", zip="49007")),
    (place("Kalamazoo City Hall", "241 W. South Street", "Kalamazoo", "Michigan", "49007"),   # Venue then street, state spelled out
     Location(street="241 W. South Street", venue="Kalamazoo City Hall", city="Kalamazoo", state="MI", zip="49007")),
    (place("201 W Kalamazoo Ave", "Room 207-A", "Kalamazoo", "MI", "49007"),                  # Street then room
     Location(street="201 W Kalamazoo Ave", venue="Room 207-A", city="Kalamazoo", state="MI", zip="49007")),
    (place(city="Kalamazoo", state="MI"), Location(city="Kalamazoo", state="MI")),           # Blank parts skipped
    (place(), None),                                                                          # Every part blank
    (None, None),                                                                             # No location at all
]

# An agenda PDF links the meeting's portal page, and no agenda gives no link: (files, expected)
agendaLinkCases = [
    ([{"fileId": 1, "type": "Agenda", "url": "agenda.pdf"}], "https://kalamazoomi.portal.civicclerk.com/event/2541/files"),
    ([], None),                                                      # Nothing posted yet
    ([{"fileId": 3, "type": "Minutes", "url": "minutes.pdf"}], None), # Only files that aren't an agenda
]

class TestCivicClerkFetcher:
    # The start time is kept as written, so 18:00 stays 18:00 and isn't shifted from UTC
    def test_keeps_start_time(self, monkeypatch):
        use_fake_api(monkeypatch, [sampleEvent])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings[0].date == date(2026, 12, 2)
        assert meetings[0].time == time(18, 0)

    # Only agenda PDFs are kept, so minutes and other files are never read as an agenda
    def test_keeps_only_agenda_pdfs(self, monkeypatch):
        files = [
            {"fileId": 1, "type": "Agenda", "url": "agenda.pdf"},
            {"fileId": 2, "type": "Agenda Packet", "url": "packet.PDF"},
            {"fileId": 3, "type": "Minutes", "url": "minutes.pdf"},   # Not an agenda
            {"fileId": 4, "type": "Agenda", "url": "agenda.docx"},    # Not a PDF
        ]
        use_fake_api(monkeypatch, [make_event(publishedFiles=files)])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings[0].pdf_links == [file_link(1), file_link(2)]

    # Each address in locationCases is split as expected, whichever order address1 and address2 come in
    @pytest.mark.parametrize("location, expected", locationCases)
    def test_splits_location(self, monkeypatch, location, expected):
        use_fake_api(monkeypatch, [make_event(eventLocation=location)])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings[0].location == expected

    # Each case in agendaLinkCases gets the expected link, so readers only get a link once there's an agenda to open
    @pytest.mark.parametrize("files, expected", agendaLinkCases)
    def test_links_agenda_page(self, monkeypatch, files, expected):
        use_fake_api(monkeypatch, [make_event(publishedFiles=files)])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings[0].agenda_packet_url == expected

    # A failed later page keeps the meetings already fetched, so one bad page doesn't lose a whole site
    def test_keeps_earlier_pages_on_error(self, monkeypatch):
        # page 1 holds one meeting, and page 2 fails
        use_fake_api(monkeypatch, [sampleEvent], requests.ConnectionError("network down"))
        meetings = CivicClerkFetcher().fetch(portalUrl)

        # The meeting from page 1 still comes back
        assert len(meetings) == 1

#=====================================================================#
