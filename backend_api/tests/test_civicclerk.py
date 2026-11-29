import pytest
import requests
from datetime import date, time, timedelta
from fetchers import civicclerk
from fetchers.civicclerk import CivicClerkFetcher
from models import Location

#=====================================================================#
#============================ Fake API ==============================#

portalUrl = "https://kalamazoomi.portal.civicclerk.com"
nextWeek = date.today() + timedelta(days=7)  # Inside the fetcher's date window whenever the tests run

# A start as CivicClerk's API writes it, this many days from today at 6 p.m. (its "Z" time is local time, not UTC)
def start_in(daysFromToday):
    day = date.today() + timedelta(days=daysFromToday)
    return f"{day}T18:00:00Z"

# One event as CivicClerk's API sends it
sampleEvent = {
    "id": 2541,
    "eventName": "City Commission",
    "startDateTime": start_in(7),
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

# Events outside today to a year ahead are skipped: (start, kept)
dateWindowCases = [
    (start_in(-1),  False),  # Yesterday
    (start_in(0),   True),   # Today
    (start_in(365), True),   # Last day of the window
    (start_in(366), False),  # One day past it, which the API doesn't stop
]

class TestCivicClerkFetcher:
    # The start time is kept as written, so 18:00 stays 18:00 and isn't shifted from UTC
    def test_keeps_start_time(self, monkeypatch):
        use_fake_api(monkeypatch, [sampleEvent])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings[0].date == nextWeek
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

    # Each start in dateWindowCases is kept or skipped as expected, so only upcoming meetings go on
    @pytest.mark.parametrize("start, kept", dateWindowCases)
    def test_skips_events_outside_window(self, monkeypatch, start, kept):
        use_fake_api(monkeypatch, [make_event(startDateTime=start)])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert (len(meetings) == 1) == kept

    # An event outside the window is skipped before its other fields are read, so one odd far-off event can't fail the site
    def test_skips_far_event_before_reading_it(self, monkeypatch):
        farEvent = make_event(startDateTime=start_in(366))
        del farEvent["id"]
        use_fake_api(monkeypatch, [farEvent])
        meetings = CivicClerkFetcher().fetch(portalUrl)
        assert meetings == []

    # A failed later page keeps the meetings already fetched, so one bad page doesn't lose a whole site
    def test_keeps_earlier_pages_on_error(self, monkeypatch):
        # page 1 holds one meeting, and page 2 fails
        use_fake_api(monkeypatch, [sampleEvent], requests.ConnectionError("network down"))
        meetings = CivicClerkFetcher().fetch(portalUrl)

        # The meeting from page 1 still comes back
        assert len(meetings) == 1

#=====================================================================#
#============================ ID and version ==============================#

countyPortalUrl = "https://kalamazoocomi.portal.civicclerk.com"
agendaFile = {"fileId": 1, "type": "Agenda", "url": "agenda.pdf", "publishOn": "2026-11-25T13:46:00Z"}
packetFile = {"fileId": 2, "type": "Agenda Packet", "url": "packet.pdf", "publishOn": "2026-11-26T09:00:00Z"}
minutesFile = {"fileId": 3, "type": "Minutes", "url": "minutes.pdf", "publishOn": "2026-12-10T09:00:00Z"}

# The one meeting fetched from a portal whose API sends just this event
def fetch_one(monkeypatch, event, url=portalUrl):
    use_fake_api(monkeypatch, [event])
    return CivicClerkFetcher().fetch(url)[0]

# Edits to an event that keep its number: (changes)
eventEditCases = [
    {"eventName": "City Commission (Rescheduled)"},
    {"startDateTime": start_in(8)},
    {"eventLocation": place("241 W. South Street")},
    {"publishedFiles": [agendaFile]},
]

class TestMakeId:
    # Each edit in eventEditCases keeps the ID, so an edited event is still the same meeting
    @pytest.mark.parametrize("changes", eventEditCases)
    def test_edit_keeps_id(self, monkeypatch, changes):
        before = fetch_one(monkeypatch, sampleEvent)
        after = fetch_one(monkeypatch, make_event(**changes))
        assert after.id == before.id

    # Another event number gives a new ID, so two meetings on one portal never share one
    def test_other_event_new_id(self, monkeypatch):
        first = fetch_one(monkeypatch, sampleEvent)
        other = fetch_one(monkeypatch, make_event(id=2542))
        assert other.id != first.id

    # The same event number on another portal gives a new ID, so City and County meetings never share one
    def test_other_portal_new_id(self, monkeypatch):
        city = fetch_one(monkeypatch, sampleEvent)
        county = fetch_one(monkeypatch, sampleEvent, countyPortalUrl)
        assert county.id != city.id

versionBase = make_event(publishedFiles=[agendaFile])

# Changes a reader would notice, each giving a new version: (changes)
versionChangeCases = [
    {"eventName": "City Commission (Rescheduled)"},
    {"startDateTime": start_in(8)},
    {"eventLocation": place("241 W. South Street")},
    {"publishedFiles": [agendaFile, packetFile]},                                # Packet added
    {"publishedFiles": [dict(agendaFile, publishOn="2026-11-27T08:00:00Z")]},    # Agenda posted again
]

class TestMakeVersion:
    # Each change in versionChangeCases gives a new version, so the meeting is read again
    @pytest.mark.parametrize("changes", versionChangeCases)
    def test_change_new_version(self, monkeypatch, changes):
        changedEvent = dict(versionBase)
        changedEvent.update(changes)

        before = fetch_one(monkeypatch, versionBase)
        after = fetch_one(monkeypatch, changedEvent)
        assert after.version != before.version

    # Minutes added later keep the version, since only agenda files can change what is read
    def test_minutes_keep_version(self, monkeypatch):
        before = fetch_one(monkeypatch, versionBase)
        after = fetch_one(monkeypatch, make_event(publishedFiles=[agendaFile, minutesFile]))
        assert after.version == before.version

    # The same files in another order keep the version, so an API listing them differently doesn't count as a change
    def test_file_order_keeps_version(self, monkeypatch):
        before = fetch_one(monkeypatch, make_event(publishedFiles=[agendaFile, packetFile]))
        after = fetch_one(monkeypatch, make_event(publishedFiles=[packetFile, agendaFile]))
        assert after.version == before.version

#=====================================================================#
