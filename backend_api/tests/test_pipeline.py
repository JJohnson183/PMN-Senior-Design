from datetime import date
import pipeline
from models import Meeting
from pipeline import read_all_sites

#=====================================================================#
#============================ Fake sites ==============================#

goodMeeting = Meeting("Good Site Meeting", date(2026, 12, 2), [])

# What each fake site gives back: a list of meetings, None (couldn't be read), or an error to raise
fakeSites = {
    "good-site": [goodMeeting],
    "empty-site": [],
    "unreadable-site": None,
    "crashing-site": RuntimeError("unexpected crash"),
}

# Stands in for read_site: hands back the fake site's result, or raises it if it's an error
def fake_read_site(url):
    result = fakeSites[url]
    if isinstance(result, Exception):
        raise result
    return result

#=====================================================================#
#============================ All sites ==============================#

# A site that can't be read maps to None, and the other sites' meetings still come back
def test_read_all_sites_marks_unreadable_site(monkeypatch):
    # Replace the real read_site call with fake_read_site
    monkeypatch.setattr(pipeline, "read_site", fake_read_site)

    meetingsBySite = read_all_sites(["unreadable-site", "good-site"])

    assert meetingsBySite["unreadable-site"] is None
    assert meetingsBySite["good-site"] == [goodMeeting]


# A site that crashes maps to None, and the sites after it still run
def test_read_all_sites_survives_crashing_site(monkeypatch):
    monkeypatch.setattr(pipeline, "read_site", fake_read_site)

    meetingsBySite = read_all_sites(["crashing-site", "good-site"])

    assert meetingsBySite["crashing-site"] is None
    assert meetingsBySite["good-site"] == [goodMeeting]


# A site with no meetings maps to an empty list, so it isn't mistaken for a failed one
def test_read_all_sites_empty_site_not_failed(monkeypatch):
    monkeypatch.setattr(pipeline, "read_site", fake_read_site)

    meetingsBySite = read_all_sites(["empty-site"])

    assert meetingsBySite == {"empty-site": []}

#=====================================================================#
