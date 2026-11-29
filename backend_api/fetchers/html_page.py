from fetchers.base_fetcher import Fetcher
from models import Meeting
from utils.dates import extract_date, in_date_range
from utils.fingerprint import fingerprint
import requests
from bs4 import BeautifulSoup # Used for parsing HTML content for extracting links
from urllib.parse import urljoin
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor


uploadWindowDays = 30  # Undated PDFs uploaded longer ago than this are too old to be an upcoming agenda
headerWorkers = 10     # Header requests sent at once, one at a time is slow

#============================= Page links ==============================#

# The page's PDF links with their text and date, leaving out ones dated outside the window
def find_pdf_links(html: str, page_url: str, today: date) -> list[dict]:
    # 1) Read the HTML into tags that can be searched
    soup = BeautifulSoup(html, 'html.parser') 
    links = []

    # 2) Find all the links on the page and loop through them
    for link in soup.find_all('a', href=True):
        # 2.1) Skip links that aren't PDFs
        href = link['href']
        if not href.lower().endswith('.pdf'):
            continue

        # 2.2) Date from the link text, else the file name
        title = link.get_text(strip=True)
        meeting_date = extract_date(title) or extract_date(href)

        # 2.3) Skip dated links outside the window (undated ones may get a date from their PDF)
        is_dated = meeting_date is not None
        if is_dated and not in_date_range(meeting_date, today):
            continue
        links.append({"title": title, "date": meeting_date, "pdf_url": urljoin(page_url, href)})
    return links

#============================= File info ==============================#

# A PDF's stamp (ETag, or Last-Modified) and upload date, read from its headers without downloading it
def read_file_info(pdf_url: str) -> tuple[str | None, date | None]:
    # 1) Ask for the headers only
    try:
        response = requests.head(pdf_url, timeout=10, allow_redirects=True)
    except requests.RequestException:
        return None, None
    etag = response.headers.get("ETag")
    modified = response.headers.get("Last-Modified")

    # 2) Prefer the ETag, a code for the file's content, over Last-Modified, which is only when it was saved
    stamp = etag or modified

    # 3) Turn Last-Modified into the upload date ("Sun, 29 Nov 2026 14:02:11 GMT" -> 2026-11-29), or None if it can't be read
    uploaded = None
    if modified:
        try:
            uploaded = parsedate_to_datetime(modified).date()
        except (ValueError, TypeError):
            pass
    return stamp, uploaded

#=================================== HTML Page ==============================================#
# A plain web page that lists agenda PDF links (doesn't work for ones that load content dynamically with JavaScript)
class HtmlPageFetcher(Fetcher):
    # Fetch all PDF links from the page, one meeting per link
    def fetch(self, url: str) -> list[Meeting]:
        # 1) Fetch the webpage content (HTML)
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        # 2) Collect each PDF link with its text and date
        today = date.today()
        links = find_pdf_links(response.text, url, today)

        # 3) Read each kept PDF's stamp and upload date, several at a time
        pdf_urls = [link["pdf_url"] for link in links]
        with ThreadPoolExecutor(max_workers=headerWorkers) as pool:
            file_infos = list(pool.map(read_file_info, pdf_urls))

        # 4) Turn each link into a meeting
        oldest_upload = today - timedelta(days=uploadWindowDays)
        meetings = []
        for link, file_info in zip(links, file_infos):
            stamp, uploaded = file_info

            # 4.1) Skip undated files uploaded too long ago to be an upcoming agenda (kept if the server doesn't say)
            is_undated = link["date"] is None
            is_old_upload = uploaded is not None and uploaded < oldest_upload
            if is_undated and is_old_upload:
                continue
            meetings.append(self.make_meeting(link, stamp))

        # 5) Return the list of meetings
        return meetings

    # Turn one PDF link into a meeting with its ID and version
    def make_meeting(self, link: dict, stamp: str | None) -> Meeting:
        # The PDF is also the agenda link, since it opens in the browser
        entry = {"pdf_url": link["pdf_url"], "link_text": link["title"], "file_stamp": stamp}
        return Meeting(
            id=self.make_id(entry),
            version=self.make_version(entry),
            title=link["title"],
            date=link["date"],
            pdf_links=[link["pdf_url"]],
            agenda_packet_url=link["pdf_url"],
        )

    #======================== Meeting ID and version ========================#

    # The PDF link, since a plain page gives its meetings no other number
    def make_id(self, entry: dict) -> str:
        return fingerprint([entry["pdf_url"]])

    # The link text and the file's stamp, so a renamed link or a replaced file counts as a change
    def make_version(self, entry: dict) -> str:
        return fingerprint([entry["link_text"], entry["file_stamp"]])
