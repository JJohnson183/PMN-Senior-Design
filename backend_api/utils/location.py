import re
from models import Location

#============================ Pattern pieces ==============================#

houseNumber = r"\d{1,5}"                                                # "241", "7"
direction = r"(?:[NSEW]\.?|North|South|East|West)"                      # "W.", "West"
streetName = r"(?:\d{1,3}(?:st|nd|rd|th)|[A-Za-z]+)(?:\s+[A-Za-z]+)?"   # "South", "26th", "Trade Centre"
streetWord = r"(?:Street|St|Avenue|Ave|Drive|Dr|Road|Rd|Way|Parkway|Pkwy|Boulevard|Blvd|Lane|Ln|Court|Ct)"
state = r"(?P<state>Michigan|[A-Z]{2})"                                 # "MI", "Michigan"
zipCode = r"(?P<zip>\d{5}(?:-\d{4})?)"                                  # "49007", "49007-3726"
pieceBreaks = ",@–—"                                                    # Comma, "@" and long dashes split a line into pieces

#============================ Patterns ==============================#

# Street addresses: "241 West South Street", "612 N. Park St.", "4400 S. 26th Street"
streetPattern = re.compile(rf"\b{houseNumber}\s+(?:{direction}\s+)?{streetName}\s+{streetWord}\b", re.I)

# Backup street: text starting with a house number, up to the next comma, "@" or long dash
# "City Hall, 427 E. Alcott, Kalamazoo, MI" -> "427 E. Alcott"
houseNumberPiecePattern = re.compile(rf"(?:^|[{pieceBreaks}])\s*(?P<street>{houseNumber}\s+[A-Za-z][^{pieceBreaks}]*)")

# City line: "Kalamazoo, MI 49007", "Kalamazoo, Michigan" (the zip is optional)
cityPattern = re.compile(rf"\b(?P<city>[A-Z][A-Za-z .]*?),\s*{state}\b(?:\s+{zipCode})?")

# City line with no comma, so the zip is required to detect: "Kalamazoo MI 49009", "St. Joseph MI 49085"
# The city is one or two words of 2+ letters, so "Room B" or "Suite 4B" isn't read as part of it
noCommaCityPattern = re.compile(rf"\b(?P<city>[A-Z][A-Za-z]+\.?(?: [A-Z][A-Za-z]+)?) {state} {zipCode}\b")

# Characters trimmed from the ends of each leftover piece: "City Hall – ", " @ ", "., "
separators = " ,.;:–—-@"

#============================ Location ==============================#

# "Michigan" as "MI", any other state as given (None stays None)
def short_state(state: str | None) -> str | None:
    if state is None:
        return None
    if state.strip().lower() == "michigan":
        return "MI"
    return state.strip()

# The street in the line, or None if there isn't one
def find_street(text: str) -> str | None:
    # 1) A street the pattern knows, found even with no commas around it ("241 W. South Street")
    street = streetPattern.search(text)
    if street:
        return street[0]

    # 2) Otherwise a piece starting with a house number ("427 E. Alcott")
    piece = houseNumberPiecePattern.search(text)
    if piece:
        return piece["street"].rstrip()  # Drop a space before the next comma: "427 E. Alcott , Kalamazoo"
    return None

# The city line in the text, or None if there isn't one
def find_city_line(text: str, hasStreet: bool) -> re.Match | None:
    # 1) With a comma: "Kalamazoo, MI 49007"
    city = cityPattern.search(text)
    if city:
        return city

    # 2) No comma: only after a street since the venue sits before it and can't be misread as the city
    if hasStreet:
        return noCommaCityPattern.search(text)
    return None

# A location written as one line, split into its parts (None if the text is blank)
# "Expo Center, 2900 Lake St, Kalamazoo, MI 49048, Room B" -> street "2900 Lake St", venue "Expo Center, Room B", ...
def read_location(text: str | None) -> Location | None:
    # 1) Nothing to read, otherwise one space between words ("2900  Lake Street" -> "2900 Lake Street")
    isBlank = text is None or not text.strip()
    if isBlank:
        return None
    rest = " ".join(text.split()) # remaining text after parts are extracted
    location = Location()
    leftovers = []  # Text that isn't the street or the city line, which becomes the venue

    # 2) Cut out the street, keeping the text before it for the venue
    street = find_street(rest)
    if street:
        location.street = street
        before, _, rest = rest.partition(street)
        leftovers.append(before)

    # 3) Cut out the city line from what follows the street
    hasStreet = street is not None
    city = find_city_line(rest, hasStreet)
    if city:
        location.city = city["city"].strip()
        location.state = short_state(city["state"])
        location.zip = city["zip"]
        cityLine = city[0]  # The whole match: "Kalamazoo, MI 49048"
        before, _, rest = rest.partition(cityLine)
        leftovers.append(before)
    leftovers.append(rest)

    # 4) Everything else is the venue, also so no text is lost
    venueParts = []
    for piece in leftovers:
        trimmed = piece.strip(separators)
        if trimmed:
            venueParts.append(trimmed)
    if venueParts:
        location.venue = ", ".join(venueParts)
    return location

#=====================================================================#
