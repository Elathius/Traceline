import requests
from pathlib import Path

url = "http://localhost:8000/match"


# Get paths relative to this script's location
SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR.parent / "data" / "testingdata"

files = [
    ("run1_file", ("test2007.csv", open(DATA_DIR / "test2007.csv", "rb"), "text/csv")),
    ("run2_file", ("test2015.csv", open(DATA_DIR / "test2015.csv", "rb"), "text/csv")),
]

# Optional query parameters for dates
params = {
    "run1_year": 2007,
    "run2_year": 2015,
    "run1_date": "2007-06-19",
    "run2_date": "2015-05-06",
}

response = requests.post(url, files=files, params=params)

print(response.json())
