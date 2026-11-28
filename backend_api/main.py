import os
from models import Meeting, Site
from pipeline import read_all_sites


# Sites to run (uncomment more to try them)
sites = [
    Site("https://kalamazoomi.portal.civicclerk.com", "City of Kalamazoo"),
    Site("https://kalamazoocomi.portal.civicclerk.com", "Kalamazoo County"),
    # Site("https://www.oshtemo.org/Boards-Committees/Township-Board/Township-Board-Agenda-Packets", "Oshtemo Township", "Township Board"),
    # Site("https://www.oshtemo.org/Boards-Committees/Planning-Commission/Planning-Commission-Agenda-Packets", "Oshtemo Township", "Planning Commission"),
    # Site("https://www.oshtemo.org/Boards-Committees/Zoning-Board-of-Appeals/ZBA-Agenda-Packets", "Oshtemo Township", "Zoning Board of Appeals"),
    # Site("https://www.oshtemo.org/Boards-Committees/Downtown-Development-Authority/DDA-Agenda-Packets", "Oshtemo Township", "Downtown Development Authority"),
    # Site("https://www.oshtemo.org/Boards-Committees/Capital-Improvements-Committee/CIC-Agenda-Packets", "Oshtemo Township", "Capital Improvements Committee"),
    # Site("https://www.oshtemo.org/Boards-Committees/South-Drake-Road-Corridor-Improvement-Authority/SoDA-Agenda-Packets", "Oshtemo Township", "South Drake Road Corridor Improvement Authority"),
]

# https://www.ktwp.org/board-of-trustees-meetings/  (Also has multiple other urls)

def print_meeting_info(meetings: list[Meeting]) -> None:
    for meeting in meetings:
        # 1) Print the meeting's basic information
        print(f"\nTitle: {meeting.title}")
        print(f"Municipality: {meeting.municipality}")
        print(f"Committee: {meeting.committee}")
        print(f"Date: {meeting.date}")
        print(f"Time: {meeting.time}")
        print(f"Location: {meeting.location}")
        print(f"Agenda summary: {meeting.summary}")
        print(f"PDF Links: {meeting.pdf_links}")
        print(f"Agenda link: {meeting.agenda_packet_url}")

    # 2) Print a summary of the meetings
    with_pdfs = sum(meeting.has_pdfs() for meeting in meetings)
    dated = sum(meeting.date is not None for meeting in meetings)
    timed = sum(meeting.time is not None for meeting in meetings)
    located = sum(meeting.location is not None for meeting in meetings)
    print(f"\nSummary:\n==============================")
    print(f"{len(meetings)} meetings: {with_pdfs} with PDFs, {dated} with a date, {timed} with a time, {located} with a location")

def main() -> None:
    # 1) Say once if the AI is off, since each PDF skips it quietly
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("No ANTHROPIC_API_KEY set, so PDFs use manual extraction only\n")

    # 2) Fetch every site's upcoming meetings, with missing info filled from their PDFs
    meetingsBySite = read_all_sites(sites)

    # 3) Print each site's meetings, or that it failed or had none
    for url, meetings in meetingsBySite.items():
        print(f"\n===== {url}")
        if meetings is None:
            print("FAILED: the site couldn't be read")
        elif not meetings:
            print("No meetings found.")
        else:
            print_meeting_info(meetings)


if __name__ == "__main__":
    main()
