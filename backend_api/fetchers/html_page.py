from fetchers.base import Fetcher
from models import Meeting
from utils.dates import extract_date, in_date_range
import requests
from bs4 import BeautifulSoup # Used for parsing HTML content for extracting links
from urllib.parse import urljoin
from datetime import date


#=================================== HTML Page ==============================================#
# A plain web page that lists agenda PDF links (doesn't work for ones that load content dynamically with JavaScript)
class HtmlPageFetcher(Fetcher):
    # Fetch all PDF links from the page, one meeting per link
    def fetch(self, url: str) -> list[Meeting] | None:
        try:
            # 1) Fetch the webpage content (HTML)
            response = requests.get(url, timeout=10)
            response.raise_for_status()

            # 2) Parse the HTML content and turn each link that ends with ".pdf" into a meeting
            soup = BeautifulSoup(response.text, 'html.parser')
            today = date.today()
            meetings = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                if href.lower().endswith('.pdf'):
                    # 2.1) Date from the link text, otherwise the file name
                    title = link.get_text(strip=True)
                    meeting_date = extract_date(title) or extract_date(href)

                    # 2.2) Skip links dated outside today to a year ahead (undated ones may get a date from their PDF)
                    is_dated = meeting_date is not None
                    if is_dated and not in_date_range(meeting_date, today):
                        continue

                    # 2.3) The PDF is also the agenda link, since it opens in the browser
                    pdf_url = urljoin(url, href)
                    meeting = Meeting(
                        title=title,
                        date=meeting_date,
                        pdf_links=[pdf_url],
                        agenda_packet_url=pdf_url,
                    )
                    meetings.append(meeting)

            # 3) Return the list of meetings
            return meetings
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
