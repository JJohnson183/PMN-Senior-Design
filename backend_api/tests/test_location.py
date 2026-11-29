import pytest
from models import Location
from utils.location import read_location, short_state

#=====================================================================#
#============================ Read location ==============================#
# Cases are from real agendas, some cut down to the part being checked

# The street is found however it's written: (text, expected street)
streetCases = [
    ("7275 W. Main Street, Kalamazoo, MI 49009",             "7275 W. Main Street"),
    ("OSHTEMO TOWNSHIP HALL, 7275 WEST MAIN STREET",         "7275 WEST MAIN STREET"),  # All capitals
    ("City Hall Community Room — 241 W. South St.",          "241 W. South St"),        # Period after "St" left out
    ("Expo Center, 2900 Lake St, Kalamazoo, MI 49048",       "2900 Lake St"),           # No direction
    ("750 Trade Centre Way, Suite 200, Portage, MI 49002",   "750 Trade Centre Way"),   # Two-word name
    ("4400 S. 26th Street",                                  "4400 S. 26th Street"),    # Numbered street
    ("2900  Lake Street, Room B",                            "2900 Lake Street"),       # Double space collapsed
    # Backup rule: a piece starting with a house number, whatever its street word
    ("125 S Kalamazoo Mall, City Centre Events Space",       "125 S Kalamazoo Mall"),   # Street word not in the list
    ("7510 E. Q. Avenue, Scotts, MI 49088",                  "7510 E. Q. Avenue"),      # One-letter name with a period
    ('50 East "VW" Avenue, Vicksburg, MI 49009',             '50 East "VW" Avenue'),    # Quotes in the name
    ("427 E. Alcott, Kalamazoo, MI 49001",                   "427 E. Alcott"),          # No street word
    ("1 Kalamazoo Mall, Kalamazoo, MI 49007",                "1 Kalamazoo Mall"),       # One-digit house number
    ("5 N. Main St., Vicksburg, MI 49097",                   "5 N. Main St"),           # One digit, street word known
    # Numbers that aren't a street
    ("Kalamazoo Township Hall",                              None),                     # No number at all
    ("Crosstown Community Room, 2nd floor",                  None),                     # Floor number
    ("Station 2, Community Room",                            None),                     # One digit
    ("Virtually, Meeting ID: 269 842 700 170 519",           None),                     # Number inside the piece
]

# The city line is found after the street, or anywhere if there's no street: (text, expected city, state, zip)
cityCases = [
    ("7275 W. Main Street, Kalamazoo, MI 49009",             "Kalamazoo", "MI", "49009"),
    ("201 W. Kalamazoo Ave. Kalamazoo, MI 49007 Room 207A",  "Kalamazoo", "MI", "49007"),  # No comma before the city
    ("201 West Kalamazoo Avenue, Kalamazoo, Michigan",       "Kalamazoo", "MI", None),     # State spelled out, no zip
    ("750 Trade Centre Way, Suite 200, Portage, MI 49002",   "Portage",   "MI", "49002"),  # Suite between street and city
    ("Kalamazoo City Hall, Kalamazoo, MI 49007",             "Kalamazoo", "MI", "49007"),  # No street
    ("7275 W Main St Kalamazoo MI 49009",                    "Kalamazoo", "MI", "49009"),  # No comma before the state
    ("123 Main St. Suite 4B Portage MI 49002",               "Portage",   "MI", "49002"),  # No comma, suite before the city
    ("OSHTEMO TOWNSHIP HALL, 7275 WEST MAIN STREET",         None,        None, None),     # No city line
    ("Oshtemo Township Hall Kalamazoo MI 49009",             None,        None, None),     # No comma and no street, not trusted
]

# Everything that isn't the street or the city line is the venue, in order: (text, expected venue)
venueCases = [
    ("City Commission Chambers – 241 West South Street",       "City Commission Chambers"),   # Dash between
    ("Discover Kalamazoo @ 240 W. Michigan Ave.",              "Discover Kalamazoo"),         # "@" between
    ("Station 2, 1007 E. Alcott St, Community Room",           "Station 2, Community Room"),  # Before and after the street
    ("Expo Center, 2900 Lake St, Kalamazoo, MI 49048, Room B", "Expo Center, Room B"),        # After the zip
    ("201 W. Kalamazoo Ave. Kalamazoo, MI 49007 Room 207A",    "Room 207A"),                  # No comma after the zip
    ("750 Trade Centre Way, Suite 200, Portage, MI 49002",     "Suite 200"),                  # A suite isn't a street
    ("123 Main St. Suite 4B Portage MI 49002",                 "Suite 4B"),                   # Kept apart from a no-comma city
    ("VIRTUAL ZOOM MEETING",                                   "VIRTUAL ZOOM MEETING"),       # No street or city
    ("Virtually on Microsoft Teams, Meeting ID: 219 248 361",  "Virtually on Microsoft Teams, Meeting ID: 219 248 361"),  # Online, numbers kept
    ("7275 W. Main Street, Kalamazoo, MI 49009",               None),                         # Nothing left over
]

# Full lines that use every part, split into the whole expected location: (text, expected)
wholeCases = [
    # Venue on both sides of the street
    ("Expo Center, 2900 Lake St, Kalamazoo, MI 49048, Room B",
     Location(street="2900 Lake St", venue="Expo Center, Room B", city="Kalamazoo", state="MI", zip="49048")),
    # No commas around the city line
    ("201 W. Kalamazoo Ave. Kalamazoo, MI 49007 Room 207A",
     Location(street="201 W. Kalamazoo Ave", venue="Room 207A", city="Kalamazoo", state="MI", zip="49007")),
    # Dash inside the venue, suite between the street and the city
    ("Fishbeck Kalamazoo Office – Fishbeck Training Room, 750 Trade Centre Way, Suite 200, Portage, MI 49002",
     Location(street="750 Trade Centre Way", venue="Fishbeck Kalamazoo Office – Fishbeck Training Room, Suite 200",
              city="Portage", state="MI", zip="49002")),
]

class TestReadLocation:
    # Each line in streetCases gives the expected street, so the street can be shown on its own
    @pytest.mark.parametrize("text, expected", streetCases)
    def test_finds_street(self, text, expected):
        assert read_location(text).street == expected

    # Each line in cityCases gives the expected city, state and zip, so they never end up in the venue
    @pytest.mark.parametrize("text, city, state, zipCode", cityCases)
    def test_finds_city_line(self, text, city, state, zipCode):
        location = read_location(text)
        assert (location.city, location.state, location.zip) == (city, state, zipCode)

    # Each line in venueCases gives the expected venue, so no text is lost
    @pytest.mark.parametrize("text, expected", venueCases)
    def test_rest_is_venue(self, text, expected):
        assert read_location(text).venue == expected

    # Each line in wholeCases gives exactly the expected location, so no text lands in two parts or the wrong one
    @pytest.mark.parametrize("text, expected", wholeCases)
    def test_splits_whole_line(self, text, expected):
        assert read_location(text) == expected

    # Blank or missing text gives None, so the PDF can still fill the location
    @pytest.mark.parametrize("text", ["   ", "", None])
    def test_blank_gives_none(self, text):
        assert read_location(text) is None

#=====================================================================#
#============================ Short state ==============================#

# "Michigan" in any case becomes "MI", other states are only trimmed: (state, expected)
shortStateCases = [
    ("Michigan",   "MI"),
    (" michigan ", "MI"),
    ("MI",         "MI"),
    (" MI ",       "MI"),
    ("OH",         "OH"),
    (None,         None),
]

class TestShortState:
    # Each state in shortStateCases comes out as expected, so one state is never stored two ways
    @pytest.mark.parametrize("state, expected", shortStateCases)
    def test_shortens_state(self, state, expected):
        assert short_state(state) == expected

#=====================================================================#
