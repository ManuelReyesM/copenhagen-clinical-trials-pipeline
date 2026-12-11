from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "ctgov_dk.duckdb"
API_URL = "https://clinicaltrials.gov/api/v2/studies"

# None = the API returns every field (bigger download, safest on the first run).
# Once you have seen a real response you can set a comma-separated list of field names here to slim it.
FIELDS = None
QUERY_LOCATION = "Denmark"      # query.locn: country, city or facility. Country-wide so that sites listed as Soborg, Ballerup... are not missed
PAGE_SIZE = 100                 # API maximum is 1000
MAX_STUDIES = 100000            # safety cap; Denmark-wide is roughly 10k studies

# --- scope decisions (document them in the README) ---
COUNTRY = "Denmark"
# First word of the normalised city name. "Copenhagen N" and "København K" both start with these.
COPENHAGEN_AREA = {
    "copenhagen", "kobenhavn", "frederiksberg", "gentofte", "herlev", "hvidovre", "glostrup",
    "lyngby", "kongens", "hellerup", "ballerup", "bagsvaerd", "soborg", "rodovre", "taastrup",
    "hillerod", "amager", "valby", "brondby", "gladsaxe", "norrebro", "osterbro", "vanlose",
    "kastrup", "dragor", "birkerod", "farum", "holte", "virum", "charlottenlund", "klampenborg",
    "albertslund", "ishoj", "vallensbaek", "hoje",
}