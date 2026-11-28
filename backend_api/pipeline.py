from fetchers.base import Fetcher
from fetchers.civicclerk import CivicClerkFetcher
from fetchers.html_page import HtmlPageFetcher
from models import Meeting, Site
from pdf.agenda_pdf import AgendaPdf
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor


civicClerkCheck = "civicclerk.com"  # Check if the URL is from CivicClerk
maxDaysAhead = 365  # Dates further out than this are typos (e.g. "2108" for "2018"), not real meetings
uploadWindowDays = 30  # Undated PDFs uploaded longer ago than this are too old to be an upcoming agenda

# True if the date is from today to maxDaysAhead out
def in_date_range(day: date, today: date) -> bool:
    return today <= day <= today + timedelta(days=maxDaysAhead)

#============================= Core Flow ====================================#
# Pick the kind of fetcher a site needs from its URL (a plain web page unless it's CivicClerk)
def pick_fetcher(url: str) -> Fetcher:
    if civicClerkCheck in url:
        return CivicClerkFetcher()
    return HtmlPageFetcher()

# Fill a meeting's missing date, location, time and summary from its first PDF (True if the PDF was read)
def fill_missing_info(meeting: Meeting) -> bool:
    # 1) Skip meetings with no PDF or nothing missing
    if not meeting.has_pdfs() or None not in (meeting.date, meeting.location, meeting.time, meeting.summary):
        return False

    # 2) Undated: skip files uploaded too long ago to be an upcoming agenda (read it if the server doesn't say)
    pdf = AgendaPdf(meeting.pdf_links[0])
    if meeting.date is None:
        uploaded = pdf.upload_date()
        if uploaded and uploaded < date.today() - timedelta(days=uploadWindowDays):
            return False

    # 3) Read the PDF and extract info (a crash only loses this meeting's PDF info)
    try:
        info = pdf.meeting_info()
    except Exception as error:
        print(f"Error reading {pdf.url}: {error}")
        info = None
    if info is None:
        return False

    # 4) Fill in any missing info from the PDF
    meeting.date = meeting.date or info["date"]
    meeting.location = meeting.location or info["location"]
    meeting.time = meeting.time or info["time"]
    meeting.summary = meeting.summary or info["summary"]

    # 5) Return True if the meeting was successfully updated
    return True

# Fetch a site's meetings, fill missing info from their PDFs, and keep only upcoming ones
def read_site(site: Site) -> list[Meeting] | None:
    # 1) Pick the fetcher (CivicClerk or HTML) and fetch the meetings
    meetings = pick_fetcher(site.url).fetch(site.url)
    if not meetings:
        return meetings
    fetched = len(meetings)

    # 2) Mark each meeting with its site's municipality, and its committee unless the fetcher found one
    for meeting in meetings:
        meeting.municipality = site.municipality
        if meeting.committee is None:
            meeting.committee = site.committee

    # 3) Drop meetings dated outside today to a year ahead (undated ones may get a date from their PDF)
    today = date.today()
    meetings = [meeting for meeting in meetings if meeting.date is None or in_date_range(meeting.date, today)]

    # 4) Fill missing info from each meeting's PDF (10 at a time to keep it fast)
    with ThreadPoolExecutor(max_workers=10) as pool:
        read = sum(pool.map(fill_missing_info, meetings))

    # 5) Drop meetings still undated, or whose PDF date is out of range
    upcoming = [meeting for meeting in meetings if meeting.date is not None and in_date_range(meeting.date, today)]
    print(f"Read {read} PDFs, kept {len(upcoming)} of {fetched} meetings (dropped past, undated, or over a year ahead)")
    return upcoming

# Run every site one at a time and return a dict of site URL to its meetings (or None if the site couldn't be read)
def read_all_sites(sites: list[Site]) -> dict[str, list[Meeting] | None]:
    meetingsBySite = {}
    for site in sites:
        try:
            meetingsBySite[site.url] = read_site(site)
        except Exception as error:
            print(f"Error running {site.url}: {error}")
            meetingsBySite[site.url] = None
    return meetingsBySite
