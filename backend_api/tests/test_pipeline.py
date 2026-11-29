from datetime import date, timedelta
import pipeline
from models import Meeting, Site
from pipeline import read_all_sites, read_site, fill_missing_info
from pdf.agenda_pdf import AgendaPdf

#=====================================================================#
#============================ Fake sites ==============================#

goodMeeting = Meeting(title="Good Site Meeting", date=date(2026, 12, 2), pdf_links=[])

goodSite = Site("good-site", "Good Township")
emptySite = Site("empty-site", "Empty Township")
unreadableSite = Site("unreadable-site", "Unreadable Township")
crashingSite = Site("crashing-site", "Crashing Township")

# What each fake site URL gives back: a list of meetings, None (couldn't be read), or an error to raise
fakeSites = {
    "good-site": [goodMeeting],
    "empty-site": [],
    "unreadable-site": None,
    "crashing-site": RuntimeError("unexpected crash"),
}

# Stands in for read_site: hands back the fake site's result, or raises it if it's an error
def fake_read_site(site):
    result = fakeSites[site.url]
    if isinstance(result, Exception):
        raise result
    return result

#=====================================================================#
#============================ One site ==============================#

# Stands in for a fetcher: hands back the meetings it was given, without going online
class FakeFetcher:
    def __init__(self, meetings):
        self.meetings = meetings

    def safe_fetch(self, url):
        return self.meetings

# A meeting a week out with no PDFs, so read_site keeps it and reads nothing
def upcoming_meeting(committee=None):
    nextWeek = date.today() + timedelta(days=7)
    return Meeting(title="Board Meeting", date=nextWeek, pdf_links=[], committee=committee)

# Make read_site use a FakeFetcher with these meetings, for this test only
def use_fake_fetcher(monkeypatch, meetings):
    monkeypatch.setattr(pipeline, "pick_fetcher", lambda url: FakeFetcher(meetings))

class TestReadSite:
    # Meetings carry their site's municipality and committee, since the fetchers can't know them
    def test_fills_site_info(self, monkeypatch):
        use_fake_fetcher(monkeypatch, [upcoming_meeting()])
        site = Site("board-page", "Oshtemo Township", "Township Board")

        meetings = read_site(site)

        assert meetings[0].municipality == "Oshtemo Township"
        assert meetings[0].committee == "Township Board"

    # A committee the fetcher found is kept, so a site-wide value never overwrites a meeting's own
    def test_keeps_fetched_committee(self, monkeypatch):
        use_fake_fetcher(monkeypatch, [upcoming_meeting(committee="Planning Commission")])
        site = Site("board-page", "Oshtemo Township", "Township Board")

        meetings = read_site(site)

        assert meetings[0].committee == "Planning Commission"

#=====================================================================#
#============================ All sites ==============================#

class TestReadAllSites:
    # A site that can't be read maps to None, and the other sites' meetings still come back
    def test_marks_unreadable_site(self, monkeypatch):
        # Replace the real read_site call with fake_read_site
        monkeypatch.setattr(pipeline, "read_site", fake_read_site)

        meetingsBySite = read_all_sites([unreadableSite, goodSite])

        assert meetingsBySite["unreadable-site"] is None
        assert meetingsBySite["good-site"] == [goodMeeting]

    # A site that crashes maps to None, and the sites after it still run
    def test_survives_crashing_site(self, monkeypatch):
        monkeypatch.setattr(pipeline, "read_site", fake_read_site)

        meetingsBySite = read_all_sites([crashingSite, goodSite])

        assert meetingsBySite["crashing-site"] is None
        assert meetingsBySite["good-site"] == [goodMeeting]

    # A site with no meetings maps to an empty list, so it isn't mistaken for a failed one
    def test_empty_site_not_failed(self, monkeypatch):
        monkeypatch.setattr(pipeline, "read_site", fake_read_site)

        meetingsBySite = read_all_sites([emptySite])

        assert meetingsBySite == {"empty-site": []}

#=====================================================================#
#============================ PDF info ==============================#

# Stands in for AgendaPdf.meeting_info: crashes the way a bug in reading a PDF would
def crash_reading_pdf(self):
    raise RuntimeError("unexpected crash")

class TestFillMissingInfo:
    # A crash reading one PDF only loses that meeting's PDF info, so the rest of the site still runs
    def test_survives_crashing_pdf(self, monkeypatch):
        monkeypatch.setattr(AgendaPdf, "meeting_info", crash_reading_pdf)
        meeting = Meeting(title="Crashing PDF Meeting", date=date(2026, 12, 2), pdf_links=["agenda.pdf"])

        filled = fill_missing_info(meeting)

        assert filled is False
        assert meeting.location is None

#=====================================================================#
