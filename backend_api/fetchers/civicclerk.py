from fetchers.base_fetcher import Fetcher
from models import Meeting
from utils.location import read_location
from utils.dates import in_date_range
from utils.fingerprint import fingerprint
import requests
from urllib.parse import urlparse
from datetime import date, datetime


civicClerkFileTypes = ("Agenda", "Agenda Packet")  # Only keep these kinds of files

#============================= Events ==============================#

# Get the portal's events from today onward, following each "next page" link (15 per page)
def fetch_events(api: str, today: date) -> list[dict]:
    events = []
    next_url = f"{api}/Events"
    params = {"$filter": f"startDateTime ge {today}", "$orderby": "startDateTime"}
    try:
        while next_url:
            response = requests.get(next_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            events += data["value"]
            next_url = data.get("@odata.nextLink")
            params = None  # The "next page" link already includes the filters
    except requests.RequestException as e:
        # Keep the events already fetched (later pages can't be reached without this one's "next page" link)
        print(f"Error fetching {next_url}, results may be incomplete: {e}")
    return events

# The event's files that are PDFs and of the desired type (agenda files)
def find_agenda_files(event: dict) -> list[dict]:
    agenda_files = []
    for file in event.get("publishedFiles", []):
        is_pdf = file.get("url", "").lower().endswith(".pdf")
        valid_type = file.get("type") in civicClerkFileTypes
        
        if is_pdf and valid_type:
            agenda_files.append(file)
    return agenda_files

# The event's address as one line, or "" if it has none
def join_location(event: dict) -> str:
    # 1) Read the address fields (address1 and address2 can be a place, a street or a room, in either order)
    place = event.get("eventLocation") or {}
    state = place.get("state") or ""
    zip_code = place.get("zipCode") or ""
    state_zip = f"{state} {zip_code}".strip()  # "MI 49007"
    parts = [place.get("address1"), place.get("address2"), place.get("city"), state_zip]

    # 2) Join the parts that are filled in: "City Hall, 241 W. South Street, Kalamazoo, MI 49007"
    filled = [part for part in parts if part]  # "if part" leaves out parts that are None or ""
    return ", ".join(filled)

#=================================== CivicClerk ==============================================#
# A CivicClerk portal (e.g. kalamazoomi.portal.civicclerk.com), read through its API
class CivicClerkFetcher(Fetcher):
    # Fetch the portal's meetings from today onward, with their agenda PDF links
    def fetch(self, url: str) -> list[Meeting]:
        # 1) Build the portal and API addresses from the portal's city name (e.g. "kalamazoomi")
        host = urlparse(url).hostname
        portal = f"https://{host}"
        tenant = host.split(".")[0]
        api = f"https://{tenant}.api.civicclerk.com/v1"

        # 2) Get events from today onward
        today = date.today()
        events = fetch_events(api, today)

        # 3) Keep every event in the date window as a meeting, even without PDFs yet
        meetings = []
        for event in events:
            # 3.1) Skip events outside the window before reading anything else from them
            start_day = datetime.fromisoformat(event["startDateTime"]).date()
            if not in_date_range(start_day, today):
                continue
            meetings.append(self.make_meeting(event, tenant, api, portal))
        return meetings

    # Turn one event into a meeting with its available PDF download links (Not all events have pdfs)
    def make_meeting(self, event: dict, tenant: str, api: str, portal: str) -> Meeting:
        # 1) Read the start as written (its "Z" is local time)
        startAt = datetime.fromisoformat(event["startDateTime"])  # "2026-10-14T18:00:00Z" -> 2026-10-14 18:00

        # 2) Link each agenda file to its download through the API
        agenda_files = find_agenda_files(event)
        pdf_links = []
        for file in agenda_files:
            link = f"{api}/Meetings/GetMeetingFileStream(fileId={file['fileId']},plainText=false)"
            pdf_links.append(link)

        # 3) Split the joined address line into street, venue and city
        location_line = join_location(event)
        location = read_location(location_line)  # None if every part is blank

        # 4) Link to the meeting's portal page, which opens its agenda (no link until an agenda is posted)
        agenda_packet_url = None
        if pdf_links:
            agenda_packet_url = f"{portal}/event/{event['id']}/files"

        # 5) Build the meeting with its ID and version
        entry = {"tenant": tenant, "event": event, "location_line": location_line, "agenda_files": agenda_files}
        return Meeting(
            id=self.make_id(entry),
            version=self.make_version(entry),
            title=event["eventName"],
            date=startAt.date(),
            pdf_links=pdf_links,
            location=location,
            time=startAt.time(),
            agenda_packet_url=agenda_packet_url,
        )

    #======================== Meeting ID and version ========================#

    # The portal's tenant and the event's number, which stay the same when the event is edited
    def make_id(self, entry: dict) -> str:
        return fingerprint([entry["tenant"], str(entry["event"]["id"])])

    # The event's name, start and location, and each agenda file's ID and posting time
    def make_version(self, entry: dict) -> str:
        # 1) The event's own fields
        event = entry["event"]
        parts = [event["eventName"], event["startDateTime"], entry["location_line"]]

        # 2) Each agenda file in fileId order, so the same files listed in another order give the same version
        files = sorted(entry["agenda_files"], key=lambda file: file["fileId"])
        for file in files:
            parts.append(str(file["fileId"]))
            parts.append(file.get("publishOn")) # Append None if the field is missing
        return fingerprint(parts)
