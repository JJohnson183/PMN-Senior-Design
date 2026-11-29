import re
from models import Location

#============================ Patterns ==============================#

# Street addresses: "241 West South Street", "612 N. Park St.", "4400 S. 26th Street"
streetPattern = re.compile(
    r"\b\d{2,5}\s+(?:[NSEW]\.?\s+|North\s+|South\s+|East\s+|West\s+)?(?:\d{1,3}(?:st|nd|rd|th)|[A-Za-z]+)(?:\s+[A-Za-z]+)?\s+"
    r"(?:Street|St|Avenue|Ave|Drive|Dr|Road|Rd|Way|Parkway|Pkwy|Boulevard|Blvd|Lane|Ln|Court|Ct)\b", re.I)

# City, state and optional zip: "Kalamazoo, MI 49007", "Kalamazoo, Michigan"
cityPattern = re.compile(r"\b([A-Z][A-Za-z .]*?),\s*(Michigan|[A-Z]{2})\b(?:\s+(\d{5}(?:-\d{4})?))?")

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

# A location written as one line, split into its parts (None if the text is blank)
# "Expo Center, 2900 Lake St, Kalamazoo, MI 49048, Room B" -> street "2900 Lake St", venue "Expo Center, Room B", ...
def read_location(text: str | None) -> Location | None:
    # 1) Nothing to read
    isBlank = text is None or not text.strip()
    if isBlank:
        return None
    location = Location()
    leftovers = []

    # 2) The street, if there is one ("241 W. South Street")
    rest = text # remaining text after parts are extracted
    street = streetPattern.search(text)
    if street:
        location.street = street.group(0)
        leftovers.append(text[:street.start()])
        rest = text[street.end():]

    # 3) The city, state and zip, after the street if there is one ("Kalamazoo, MI 49007")
    city = cityPattern.search(rest)
    if city:
        location.city = city.group(1).strip()
        location.state = short_state(city.group(2))
        location.zip = city.group(3)
        leftovers.append(rest[:city.start()])
        rest = rest[city.end():]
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
