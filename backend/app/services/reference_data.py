# ════════════════════════════════════════════════════════════════
# Static reference data — seed source for the markets collection
# and the city list used by the simulator.
# ════════════════════════════════════════════════════════════════

CITIES = [
    {"city": "Dallas, TX", "lat": 32.7767, "lng": -96.7970},
    {"city": "Fort Worth, TX", "lat": 32.7555, "lng": -97.3308},
    {"city": "Chicago, IL", "lat": 41.8781, "lng": -87.6298},
    {"city": "Atlanta, GA", "lat": 33.7490, "lng": -84.3880},
    {"city": "Memphis, TN", "lat": 35.1495, "lng": -90.0490},
    {"city": "Houston, TX", "lat": 29.7604, "lng": -95.3698},
    {"city": "Los Angeles, CA", "lat": 34.0522, "lng": -118.2437},
    {"city": "Long Beach, CA", "lat": 33.7701, "lng": -118.1937},
    {"city": "Kansas City, MO", "lat": 39.0997, "lng": -94.5786},
    {"city": "Nashville, TN", "lat": 36.1627, "lng": -86.7816},
    {"city": "Phoenix, AZ", "lat": 33.4484, "lng": -112.0740},
    {"city": "Denver, CO", "lat": 39.7392, "lng": -104.9903},
    {"city": "Indianapolis, IN", "lat": 39.7684, "lng": -86.1581},
    {"city": "Louisville, KY", "lat": 38.2527, "lng": -85.7585},
    {"city": "Columbus, OH", "lat": 39.9612, "lng": -82.9988},
    {"city": "Cincinnati, OH", "lat": 39.1031, "lng": -84.5120},
    {"city": "Charlotte, NC", "lat": 35.2271, "lng": -80.8431},
    {"city": "Philadelphia, PA", "lat": 39.9526, "lng": -75.1652},
    {"city": "Minneapolis, MN", "lat": 44.9778, "lng": -93.2650},
    {"city": "Pittsburgh, PA", "lat": 40.4406, "lng": -79.9959},
    {"city": "Detroit, MI", "lat": 42.3314, "lng": -83.0458},
    {"city": "Greenville, SC", "lat": 34.8526, "lng": -82.3940},
    {"city": "Washington, DC", "lat": 38.9072, "lng": -77.0369},
    {"city": "Seattle, WA", "lat": 47.6062, "lng": -122.3321},
    {"city": "New Orleans, LA", "lat": 29.9511, "lng": -90.0715},
    {"city": "Baton Rouge, LA", "lat": 30.4515, "lng": -91.1871},
    {"city": "Norfolk, VA", "lat": 36.8508, "lng": -76.2859},
    {"city": "Colorado Springs, CO", "lat": 38.8339, "lng": -104.8214},
    {"city": "Miami, FL", "lat": 25.7617, "lng": -80.1918},
    {"city": "Orlando, FL", "lat": 28.5383, "lng": -81.3792},
    {"city": "Little Rock, AR", "lat": 34.7465, "lng": -92.2896},
    {"city": "Albany, NY", "lat": 42.6526, "lng": -73.7562},
    {"city": "Syracuse, NY", "lat": 43.0481, "lng": -76.1474},
    {"city": "Sioux Falls, SD", "lat": 43.5446, "lng": -96.7311},
    {"city": "Fort Wayne, IN", "lat": 41.0793, "lng": -85.1394},
    {"city": "San Antonio, TX", "lat": 29.4241, "lng": -98.4936},
    {"city": "Austin, TX", "lat": 30.2672, "lng": -97.7431},
]

# Base market intelligence — outbound strength score (0-100),
# approximate loads/day, and average rate per mile.
MARKET_BASE = {
    "Chicago, IL": {"score": 70.3, "loadsPerDay": 35, "rpm": 2.58, "desc": "Active truck freight market — good reload availability (FAF5.7.1 real data)"},
    "Dallas, TX": {"score": 100.0, "loadsPerDay": 62, "rpm": 2.7, "desc": "Top-tier truck freight hub — reload fast, rates strong (FAF5.7.1 real data)"},
    "Fort Worth, TX": {"score": 100.0, "loadsPerDay": 62, "rpm": 2.7, "desc": "Top-tier truck freight hub — reload fast, rates strong (FAF5.7.1 real data)"},
    "Atlanta, GA": {"score": 57.1, "loadsPerDay": 24, "rpm": 2.53, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Los Angeles, CA": {"score": 98.1, "loadsPerDay": 60, "rpm": 2.69, "desc": "Top-tier truck freight hub — reload fast, rates strong (FAF5.7.1 real data)"},
    "Long Beach, CA": {"score": 86, "loadsPerDay": 580, "rpm": 2.48, "desc": "Port freight hub"},
    "Houston, TX": {"score": 85.7, "loadsPerDay": 49, "rpm": 2.64, "desc": "Top-tier truck freight hub — reload fast, rates strong (FAF5.7.1 real data)"},
    "Kansas City, MO": {"score": 35.0, "loadsPerDay": 5, "rpm": 2.44, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Memphis, TN": {"score": 33.9, "loadsPerDay": 5, "rpm": 2.44, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Columbus, OH": {"score": 44.9, "loadsPerDay": 13, "rpm": 2.48, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Louisville, KY": {"score": 36.9, "loadsPerDay": 6, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Cincinnati, OH": {"score": 32.1, "loadsPerDay": 5, "rpm": 2.43, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Charlotte, NC": {"score": 37.0, "loadsPerDay": 6, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Nashville, TN": {"score": 45.5, "loadsPerDay": 14, "rpm": 2.48, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Indianapolis, IN": {"score": 41.3, "loadsPerDay": 10, "rpm": 2.47, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "San Antonio, TX": {"score": 63.1, "loadsPerDay": 29, "rpm": 2.55, "desc": "Active truck freight market — good reload availability (FAF5.7.1 real data)"},
    "Austin, TX": {"score": 61.3, "loadsPerDay": 28, "rpm": 2.55, "desc": "Active truck freight market — good reload availability (FAF5.7.1 real data)"},
    "Philadelphia, PA": {"score": 32.4, "loadsPerDay": 5, "rpm": 2.43, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Minneapolis, MN": {"score": 55.3, "loadsPerDay": 22, "rpm": 2.52, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Pittsburgh, PA": {"score": 44.3, "loadsPerDay": 13, "rpm": 2.48, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Detroit, MI": {"score": 51.5, "loadsPerDay": 19, "rpm": 2.51, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Greenville, SC": {"score": 36.6, "loadsPerDay": 6, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Phoenix, AZ": {"score": 46.9, "loadsPerDay": 15, "rpm": 2.49, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Washington, DC": {"score": 29.5, "loadsPerDay": 5, "rpm": 2.42, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Denver, CO": {"score": 43.7, "loadsPerDay": 12, "rpm": 2.47, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Seattle, WA": {"score": 55.3, "loadsPerDay": 22, "rpm": 2.52, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "New Orleans, LA": {"score": 40.2, "loadsPerDay": 9, "rpm": 2.46, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Baton Rouge, LA": {"score": 36.9, "loadsPerDay": 6, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Norfolk, VA": {"score": 36.4, "loadsPerDay": 6, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
    "Colorado Springs, CO": {"score": 58, "loadsPerDay": 156, "rpm": 2.38, "desc": "Military + manufacturing"},
    "Miami, FL": {"score": 61.1, "loadsPerDay": 27, "rpm": 2.54, "desc": "Active truck freight market — good reload availability (FAF5.7.1 real data)"},
    "Orlando, FL": {"score": 41.2, "loadsPerDay": 10, "rpm": 2.46, "desc": "Moderate truck market — plan reload in advance (FAF5.7.1 real data)"},
    "Little Rock, AR": {"score": 45, "loadsPerDay": 112, "rpm": 2.08, "desc": "Small regional market"},
    "Albany, NY": {"score": 42, "loadsPerDay": 98, "rpm": 2.15, "desc": "Limited outbound options"},
    "Syracuse, NY": {"score": 38, "loadsPerDay": 87, "rpm": 2.2, "desc": "Small Northeast market"},
    "Sioux Falls, SD": {"score": 35, "loadsPerDay": 78, "rpm": 2.18, "desc": "Small Midwest market"},
    "Fort Wayne, IN": {"score": 37.6, "loadsPerDay": 7, "rpm": 2.45, "desc": "Thin truck market — deadhead risk, negotiate rate premium (FAF5.7.1 real data)"},
}

EQUIPMENT_TYPES = ["Dry Van", "Reefer", "Flatbed", "Step Deck", "Tanker"]
BROKERS = ["DAT", "CH Robinson", "Echo", "Coyote", "Uber Freight", "NetMile Direct"]

CARRIER_COMPANIES_SEED = [
    {"name": "Midwest Express LLC", "trucks": 12, "onTimePct": 96, "acceptRatePct": 91, "avgRatePerMile": 2.35, "grade": "A+", "tenderAcceptProbability": 94, "safetyScore": 92},
    {"name": "Apex Transport Co", "trucks": 8, "onTimePct": 94, "acceptRatePct": 87, "avgRatePerMile": 2.31, "grade": "A", "tenderAcceptProbability": 88, "safetyScore": 88},
    {"name": "Blue Ridge Logistics", "trucks": 3, "onTimePct": 89, "acceptRatePct": 82, "avgRatePerMile": 2.28, "grade": "B+", "tenderAcceptProbability": 79, "safetyScore": 81},
    {"name": "Southern Carriers Inc", "trucks": 5, "onTimePct": 84, "acceptRatePct": 76, "avgRatePerMile": 2.22, "grade": "B", "tenderAcceptProbability": 68, "safetyScore": 75},
    {"name": "Pacific Freight LLC", "trucks": 2, "onTimePct": 78, "acceptRatePct": 71, "avgRatePerMile": 2.18, "grade": "B-", "tenderAcceptProbability": 54, "safetyScore": 70},
]

FIRST_NAMES = ["James", "Maria", "Robert", "Linda", "Michael", "Patricia", "David", "Jennifer", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas"]
LAST_NAMES = ["Wilson", "Garcia", "Johnson", "Martinez", "Davis", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "White", "Harris", "Thompson", "Lewis", "Robinson"]
TRUCK_MAKES = ["Kenworth", "Peterbilt", "Freightliner", "Volvo", "Mack"]
