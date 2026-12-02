"""Confirmed business facts and editable content switches.

Only facts supplied by the owner are filled in. Anything unconfirmed stays None
and its section is hidden from the public site (shown as a marked placeholder
only when NIRMITHA_SHOW_TODO=1, for owner review).
"""
import os

BUSINESS = {
    "name": "Nirmitha Interios & Constructions",
    "short": "Nirmitha",
    "owner": "N. Vivek",
    "owner_full": "Nimshakavi Vivek",
    "founded": "2024",
    "designation": "Interior Designer",
    "primary_location": "Jagtial, Telangana, India",
    "coverage": "All over Telangana",
}

# Enquiry notification email. Optional: if SMTP_HOST and NOTIFY_TO are empty, enquiries are still saved
# and appear in the dashboard, and no email is attempted. Set these as environment variables.
EMAIL_SETTINGS = {
    "host": os.getenv("NIRMITHA_SMTP_HOST", "").strip(),
    "port": int(os.getenv("NIRMITHA_SMTP_PORT", "587") or 587),
    "user": os.getenv("NIRMITHA_SMTP_USER", "").strip(),
    "password": os.getenv("NIRMITHA_SMTP_PASSWORD", ""),
    "sender": os.getenv("NIRMITHA_SMTP_FROM", "").strip(),
    "notify_to": os.getenv("NIRMITHA_NOTIFY_TO", "").strip(),
}

PROPERTY_TYPES = ["Apartment", "Independent house", "Commercial building", "Plot or land", "Other"]

SHOW_TODO = os.getenv("NIRMITHA_SHOW_TODO", "0") == "1"

NAV = [
    ("Home", "home"),
    ("About Us", "about"),
    ("Services", "services"),
    ("Our Projects", "projects"),
    ("Contact", "contact"),
]

# Service descriptions are plain explanations of what each service is. They make no claims about
# timelines, prices, materials or guarantees. Owner to confirm or replace the wording.
SERVICE_GROUPS = [
    {
        "slug": "interior",
        "name": "Interior Design & Execution",
        "summary": "Interior design and 3D design for the spaces inside a building, and the execution of those designs.",
        "services": [
            {"slug": "interior-design", "name": "Interior Design", "icon": "i-interior",
             "tagline": "Rooms planned in detail",
             "desc": "Planning the layout, materials, colours, lighting and furniture of the rooms inside a home or commercial space.",
             "photo": ("interior-bedroom-wide", "Design render of a bedroom with an arched padded headboard wall and warm cove lighting")},
            {"slug": "3d-design", "name": "3D Design", "icon": "i-3d",
             "tagline": "See the design before it is built",
             "desc": "Three-dimensional views of a design, so layouts, finishes and lighting can be reviewed on screen before work begins.",
             "photo": ("interior-living", "Design render of a living room with a slatted timber television wall and a corner sofa")},
            {"slug": "interior-design-execution", "name": "Interior Design Execution", "icon": "i-execution",
             "tagline": "From design to the finished room",
             "desc": "Carrying an approved interior design out on site, so the finished rooms follow the design.",
             "photo": ("interior-bedroom-side", "Design render of a bedroom with gold-lined wardrobes, a window seat and an oval mirror")},
        ],
    },
    {
        "slug": "civil",
        "name": "Civil Construction & Planning",
        "summary": "Construction of buildings, with house planning as per Vastu and elevation designs for the exterior.",
        "services": [
            {"slug": "civil-construction", "name": "Civil Construction", "icon": "i-civil",
             "tagline": "Built to the plan",
             "desc": "Building construction carried out to approved plans and structural drawings.",
             "drawing": "civil"},
            {"slug": "house-planning-vastu", "name": "House Planning as per Vastu", "icon": "i-plan",
             "tagline": "Layouts arranged by Vastu",
             "desc": "Planning the layout of a house in line with Vastu principles, including the placement and orientation of rooms.",
             "drawing": "plan"},
            {"slug": "elevation-designs", "name": "Elevation Designs", "icon": "i-elevation",
             "tagline": "The face of the building",
             "desc": "Designs for the outer face of a building, covering its form, materials, openings and finishes.",
             "photo": ("elevation-hakim-house", "Design render of Hakim House with arched openings, grey brick panels and a perforated screen")},
        ],
    },
    {
        "slug": "technical",
        "name": "Technical & Architectural Services",
        "summary": "Measurements, digital surveys and structural drawings that support planning and building.",
        "services": [
            {"slug": "land-measurements", "name": "Land Measurements", "icon": "i-land",
             "tagline": "Plot dimensions recorded",
             "desc": "Measuring a plot of land to record its boundaries and dimensions before planning or construction.",
             "drawing": "land"},
            {"slug": "digital-surveys", "name": "Digital Surveys", "icon": "i-survey",
             "tagline": "Sites recorded digitally",
             "desc": "Recording a site's boundaries, levels and features digitally, for use in planning and design.",
             "drawing": "survey"},
            {"slug": "structural-drawings", "name": "Structural Drawings", "icon": "i-structure",
             "tagline": "Drawings for the structure",
             "desc": "Drawings that show a building's structural elements, such as foundations, columns, beams and slabs, for use in construction.",
             "drawing": "structure"},
        ],
    },
]
SERVICE_BY_SLUG = {s["slug"]: s for g in SERVICE_GROUPS for s in g["services"]}
SERVICE_SEED = [dict(s, group=g["slug"]) for g in SERVICE_GROUPS for s in g["services"]]

# Sections that need owner-approved text. None = not published.
CONTENT = {
    "philosophy": None,   # design and execution approach
    "process": None,      # confirmed stages of working with a client
    "strengths": None,    # real, confirmed business strengths
    "privacy": None,      # reviewed privacy text
}

# Project categories used by the gallery filter. Labels are proposals for the owner to confirm.
CATEGORIES = [
    {"slug": "interiors", "label": "Interiors"},
    {"slug": "elevations", "label": "Elevations"},
    {"slug": "commercial", "label": "Commercial"},
]
CATEGORY_LABEL = {c["slug"]: c["label"] for c in CATEGORIES}

# Seed records. Descriptions are PLACEHOLDERS written from what is visible in each render, so the
# owner can see the layout with real-looking text. The owner rewrites them in the dashboard.
# Location "Jagtial, Telangana" was supplied by the owner as the placeholder location.
# needs_review=1 marks a record whose text the owner has not yet confirmed.
PLACEHOLDER_LOCATION = "Jagtial, Telangana"
SEED_PROJECTS = [
    {"slug": "aruni-hospital", "title": "Aruni Hospital", "category": "commercial", "featured": 1,
     "description": ("A design for a mother and children's hospital building, shown in two facade options. "
                     "One uses dark stone cladding with a large name panel and a circular emblem. The other uses exposed "
                     "brick with vertical name lettering. Both show a ground-floor parking and entrance area."),
     "images": [
        ("commercial-aruni-dark", "Design render of Aruni Hospital, a mother and children's hospital, with a dark stone and grey facade"),
        ("commercial-aruni-brick", "Design render of Aruni Hospital with a red brick and grey facade and vertical name lettering")]},
    {"slug": "hakim-house", "title": "Hakim House", "category": "elevations", "featured": 1,
     "description": ("An elevation design in a terracotta-pink finish, with tall arched openings, grey brick panels, "
                     "perforated screens, a cantilevered balcony and a landscaped front garden with a sliding gate."),
     "images": [
        ("elevation-hakim-house", "Design render of Hakim House with arched openings, grey brick panels and a perforated screen")]},
    {"slug": "living-room-timber-slat-tv-wall", "title": "Living Room with Timber Slat TV Wall", "category": "interiors", "featured": 1,
     "description": ("A living room interior with a slatted timber feature wall behind the television, a curved cove-lit "
                     "wall panel, display niches, an L-shaped sofa and a polished stone-look floor. Framed wall panels on "
                     "the left carry decorative motifs."),
     "images": [
        ("interior-living", "Design render of a living room with a slatted timber television wall and a corner sofa")]},
    {"slug": "bedroom-wardrobes-window-seat", "title": "Bedroom with Wardrobes and Window Seat", "category": "interiors", "featured": 1,
     "description": ("A bedroom interior with full-height wardrobes in a pale finish with gold-toned strips, overhead "
                     "storage, a window seat with storage below and an oval wall mirror with a dressing shelf."),
     "images": [
        ("interior-bedroom-side", "Design render of a bedroom with gold-lined wardrobes, a window seat and an oval mirror")]},
    {"slug": "corner-house-three-storey-elevation", "title": "Three-Storey Corner House Elevation", "category": "elevations",
     "description": ("An elevation design for a three-storey corner house, combining grey and sand-toned frames, "
                     "timber slat cladding, glass and railing balconies, and a stone-clad compound wall."),
     "images": [
        ("elevation-corner-three-storey", "Design render of a three-storey corner house with grey and timber elevation features")]},
    {"slug": "brick-and-glass-balcony-elevation", "title": "House Elevation with Brick and Glass Balcony", "category": "elevations",
     "description": ("An elevation design for a two-storey corner house with exposed brick accents, a long glass-railed "
                     "balcony, a timber-slat garage panel and a covered entrance."),
     "images": [
        ("elevation-corner-jeep", "Design render of a two-storey house with brick, timber and glass balcony details")]},
    {"slug": "bedroom-arched-headboard-wall", "title": "Bedroom with Arched Headboard Wall", "category": "interiors",
     "description": ("A bedroom interior with an arched padded headboard wall lit from behind, a cove-lit ceiling, "
                     "a walnut-toned wardrobe and a built-in window seat."),
     "images": [
        ("interior-bedroom-wide", "Design render of a bedroom with an arched padded headboard wall and warm cove lighting")]},
    {"slug": "house-elevation-timber-cladding", "title": "House Elevation with Timber Cladding", "category": "elevations",
     "description": ("An elevation design for a two-storey house with a rounded balcony frame, vertical timber cladding, "
                     "a perforated screen panel, a glass balcony railing and a car porch at ground level."),
     "images": [
        ("elevation-house-name", "Design render of a two-storey house elevation with a timber panel, glass balcony and car porch")]},
    {"slug": "house-elevation-glass-balcony", "title": "House Elevation with Glass Balcony", "category": "elevations",
     "description": ("An elevation design for a two-storey house with a glass-railed balcony, timber and stone-clad "
                     "wall panels, a car porch and a landscaped front garden."),
     "images": [
        ("elevation-small-house", "Design render of a two-storey house with a glass balcony and landscaped front garden")]},
]

# About page content. None = not published.
ABOUT = {
    # Built only from facts the owner confirmed: name, role, start year and areas of work.
    "bio": ("Nimshakavi Vivek, known as N. Vivek, is an interior designer and the owner of "
            "Nirmitha Interios & Constructions, which began in 2024. His areas of work are "
            "3D design execution, civil construction, house planning, land measurements, "
            "digital surveys, elevation designs and structural drawings."),
    # Why the business started: not supplied. Sample wording is shown only in owner review mode.
    "start_story": None,
    "start_story_sample": ("Nirmitha Interios & Constructions began in 2024 to offer interior design and "
                           "construction services to clients across Telangana."),
    "philosophy": None,
    "client_process": None,
}
