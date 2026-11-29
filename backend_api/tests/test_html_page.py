import pytest
import requests
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from fetchers import html_page
from fetchers.html_page import HtmlPageFetcher, read_file_info

#=====================================================================#
#============================ Fake page ==============================#

pageUrl = "https://www.example.gov/board/agendas"

# One web page as the server sends it
class FakePage:
    def __init__(self, html):
        self.text = html

    def raise_for_status(self):
        pass

# One header reply as the server sends it
class FakeHeaders:
    def __init__(self, headers):
        self.headers = headers

# Make requests.head hand back these headers for every PDF, or raise them if they're an error, for this test only
def use_fake_headers(monkeypatch, headers):
    def fake_head(url, timeout=None, allow_redirects=None):  # Takes and ignores the real call's arguments
        if isinstance(headers, Exception):
            raise headers
        return FakeHeaders(headers)
    monkeypatch.setattr(html_page.requests, "head", fake_head)

# Make requests.get hand back a page with one PDF link per link text, and every PDF these headers, for this test only
def use_fake_page(monkeypatch, linkTexts, headers=None):
    links = []
    for number, text in enumerate(linkTexts):
        links.append(f'<a href="agenda-{number}.pdf">{text}</a>')
    page = FakePage("<html><body>" + "".join(links) + "</body></html>")
    monkeypatch.setattr(html_page.requests, "get", lambda url, timeout=None: page)
    use_fake_headers(monkeypatch, headers or {})

# The one meeting fetched from a page with a single link
def fetch_one(monkeypatch, text, headers=None):
    use_fake_page(monkeypatch, [text], headers)
    return HtmlPageFetcher().fetch(pageUrl)[0]

# A link text dated this many days from today: "December 6, 2026 Agenda"
def dated_text(daysFromToday):
    day = date.today() + timedelta(days=daysFromToday)
    return f"{day:%B} {day.day}, {day.year} Agenda"

# A Last-Modified value this many days ago, as a server writes it: "Sun, 29 Nov 2026 00:00:00 GMT"
def http_date(daysAgo):
    day = date.today() - timedelta(days=daysAgo)
    return format_datetime(datetime(day.year, day.month, day.day, tzinfo=timezone.utc), usegmt=True)

upcomingText = dated_text(7)  # A link inside the date window, so only the case being tested decides what happens

#=====================================================================#
#============================ File info ==============================#

# The stamp is the ETag first, then Last-Modified, and the upload date comes from Last-Modified: (headers, stamp, uploaded)
fileInfoCases = [
    ({"ETag": '"abc"', "Last-Modified": http_date(3)}, '"abc"',      date.today() - timedelta(days=3)),
    ({"Last-Modified": http_date(3)},                  http_date(3), date.today() - timedelta(days=3)),  # No ETag
    ({"ETag": '"abc"'},                                '"abc"',      None),  # No Last-Modified
    ({"Last-Modified": "not a date"},                  "not a date", None),  # Date can't be read
    ({},                                               None,         None),  # Neither header
    (requests.ConnectionError("network down"),         None,         None),  # Server can't be reached
]

class TestReadFileInfo:
    # Each reply in fileInfoCases gives the expected stamp and upload date, so a replaced file is noticed without a download
    @pytest.mark.parametrize("headers, stamp, uploaded", fileInfoCases)
    def test_reads_stamp_and_upload(self, monkeypatch, headers, stamp, uploaded):
        use_fake_headers(monkeypatch, headers)
        assert read_file_info("https://www.example.gov/agenda.pdf") == (stamp, uploaded)

#=====================================================================#
#============================ Fetch ==============================#

# Links dated outside today to a year ahead are skipped, undated ones are kept: (link text, kept)
dateWindowCases = [
    (dated_text(-1),        False),  # Yesterday
    (dated_text(0),         True),   # Today
    (dated_text(365),       True),   # Last day of the window
    (dated_text(366),       False),  # One day past it
    ("Zoom Instructions",   True),   # Undated, its PDF may give a date
]

# Undated links uploaded over 30 days ago are skipped, any other is kept: (link text, headers, kept)
uploadCases = [
    ("Zoom Instructions", {"Last-Modified": http_date(31)},        False),  # Undated and old
    ("Zoom Instructions", {"Last-Modified": http_date(30)},        True),   # Last day of the upload window
    ("Zoom Instructions", {},                                      True),   # Server doesn't say when
    ("Zoom Instructions", requests.ConnectionError("network down"), True),  # Server can't be reached
    (upcomingText,        {"Last-Modified": http_date(60)},        True),   # Dated, so the upload date doesn't matter
]

class TestHtmlPageFetcher:
    # Each link in dateWindowCases is kept or skipped as expected, so only links that can be upcoming meetings go on
    @pytest.mark.parametrize("text, kept", dateWindowCases)
    def test_skips_links_outside_window(self, monkeypatch, text, kept):
        use_fake_page(monkeypatch, [text])
        meetings = HtmlPageFetcher().fetch(pageUrl)
        assert (len(meetings) == 1) == kept

    # Each link in uploadCases is kept or skipped as expected, so old undated files like reports are never read
    @pytest.mark.parametrize("text, headers, kept", uploadCases)
    def test_skips_old_undated_uploads(self, monkeypatch, text, headers, kept):
        use_fake_page(monkeypatch, [text], headers)
        meetings = HtmlPageFetcher().fetch(pageUrl)
        assert (len(meetings) == 1) == kept

#=====================================================================#
#============================ ID and version ==============================#

class TestMakeId:
    # A link with new text keeps its ID, since the file it points to is still the same meeting
    def test_new_text_keeps_id(self, monkeypatch):
        before = fetch_one(monkeypatch, upcomingText)
        after = fetch_one(monkeypatch, upcomingText + " (Revised)")
        assert after.id == before.id

    # Two links on one page get different IDs, even with the same text, so two meetings never share one
    def test_other_link_new_id(self, monkeypatch):
        use_fake_page(monkeypatch, [upcomingText, upcomingText])
        meetings = HtmlPageFetcher().fetch(pageUrl)
        assert meetings[0].id != meetings[1].id

# A changed link text or file stamp gives a new version: ((text, headers) before, (text, headers) after, changed)
versionCases = [
    ((upcomingText, {"ETag": '"a"'}),             (upcomingText, {"ETag": '"b"'}),                True),   # File replaced
    ((upcomingText, {"Last-Modified": http_date(5)}), (upcomingText, {"Last-Modified": http_date(1)}), True),   # Replaced, no ETag
    ((upcomingText, {"ETag": '"a"'}),             (upcomingText + " (Revised)", {"ETag": '"a"'}), True),   # Link text changed
    ((upcomingText, {"ETag": '"a"'}),             (upcomingText, {"ETag": '"a"'}),                False),  # Nothing changed
]

class TestMakeVersion:
    # Each pair in versionCases changes the version only when the link or its file changed, so only those get read again
    @pytest.mark.parametrize("before, after, changed", versionCases)
    def test_changes_with_link_or_file(self, monkeypatch, before, after, changed):
        beforeMeeting = fetch_one(monkeypatch, *before)
        afterMeeting = fetch_one(monkeypatch, *after)
        assert (afterMeeting.version != beforeMeeting.version) == changed

#=====================================================================#
