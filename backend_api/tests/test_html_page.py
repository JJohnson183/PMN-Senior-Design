import pytest
from datetime import date, timedelta
from fetchers import html_page
from fetchers.html_page import HtmlPageFetcher

#=====================================================================#
#============================ Fake page ==============================#

pageUrl = "https://www.example.gov/board/agendas"

# One web page as the server sends it
class FakePage:
    def __init__(self, html):
        self.text = html

    def raise_for_status(self):
        pass

# Make requests.get hand back a page with one PDF link per link text, for this test only
def use_fake_page(monkeypatch, linkTexts):
    links = []
    for number, text in enumerate(linkTexts):
        links.append(f'<a href="agenda-{number}.pdf">{text}</a>')
    page = FakePage("<html><body>" + "".join(links) + "</body></html>")
    monkeypatch.setattr(html_page.requests, "get", lambda url, timeout=None: page)

# A link text dated this many days from today: "December 6, 2026 Agenda"
def dated_text(daysFromToday):
    day = date.today() + timedelta(days=daysFromToday)
    return f"{day:%B} {day.day}, {day.year} Agenda"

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

class TestHtmlPageFetcher:
    # Each link in dateWindowCases is kept or skipped as expected, so only links that can be upcoming meetings go on
    @pytest.mark.parametrize("text, kept", dateWindowCases)
    def test_skips_links_outside_window(self, monkeypatch, text, kept):
        use_fake_page(monkeypatch, [text])
        meetings = HtmlPageFetcher().fetch(pageUrl)
        assert (len(meetings) == 1) == kept

#=====================================================================#
