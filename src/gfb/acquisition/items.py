"""Items approved by the author for Command 6b (docs/DOWNLOAD_PLAN.md, review of 2026-11-23).

Approved: DL-01 (three IEC classes, CHN, RUS, ZAF), DL-02 only N54E018 and N54E021 (Kaliningrad),
DL-04, DL-05, DL-08. Struck: DL-02 Chukotka, DL-03, DL-06, DL-07. ``APPROVED_IDS`` is checked
against the manifest after the run.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

APPROVED_IDS = ("DL-01", "DL-02", "DL-04", "DL-05", "DL-08")
STRUCK_IDS = ("DL-03", "DL-06", "DL-07")

GWA_CDN = "https://gwa.cdn.nazkamapps.com/country_tifs_v4"
GWA_API = "https://globalwindatlas.info/api/gis/country"
WC_BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map"
DEM_BASE = "https://copernicus-dem-30m.s3.amazonaws.com"
EMBER_BASE = "https://files.ember-energy.org/public-downloads/generation/outputs"

LIC_GWA = "CC BY 4.0 (Global Wind Atlas 3, DTU / World Bank)"
LIC_WC = "CC BY 4.0 (ESA WorldCover 2020 v100)"
LIC_DEM = "Copernicus DEM GLO-30, free of charge under the Copernicus licence (ESA / Airbus)"
LIC_EMBER = "CC-BY-4.0 (Ember)"

DEM_INDIA_TILES = [
    "N06_00_E093_00", "N34_00_E073_00", "N34_00_E074_00", "N34_00_E075_00", "N34_00_E076_00",
    "N34_00_E077_00", "N34_00_E078_00", "N35_00_E077_00", "N35_00_E078_00",
]


@dataclass(frozen=True)
class Item:
    id: str
    layer: str
    country: str
    url: str
    dest: str  # relative to raw_new
    license: str
    note: str = ""


def all_items() -> List[Item]:
    items: List[Item] = []
    for iso in ("CHN", "RUS", "ZAF"):
        for n in (1, 2, 3):
            items.append(Item(
                "DL-01", f"gwa_capacity_factor_IEC{n}", iso,
                f"{GWA_API}/{iso}/capacity-factor_IEC{n}",
                f"gwa_capacity_factor/{iso}/{iso}_capacity_factor_IEC{n}.tif", LIC_GWA))
    for t in ("N54E018", "N54E021"):
        items.append(Item(
            "DL-02", "esa_worldcover_2020_v100", "RUS",
            f"{WC_BASE}/ESA_WorldCover_10m_2020_v100_{t}_Map.tif",
            f"land_cover/Russia/ESA_WorldCover_10m_2020_v100_{t}_Map.tif", LIC_WC, "Kaliningrad"))
    for t in DEM_INDIA_TILES:
        items.append(Item(
            "DL-04", "dem_copernicus_glo30", "IND",
            f"{DEM_BASE}/Copernicus_DSM_COG_10_{t}_DEM/Copernicus_DSM_COG_10_{t}_DEM.tif",
            f"elevation/India/Copernicus_DSM_COG_10_{t}_DEM.tif", LIC_DEM, "India north edge"))
    for name in ("release_generation_yearly_global.csv", "release_generation_yearly_lower.csv"):
        items.append(Item(
            "DL-05", "ember_yearly", "GLOBAL", f"{EMBER_BASE}/{name}", f"ember/{name}.gz", LIC_EMBER,
            "stored gzip bytes (pandas reads .csv.gz); current link, the old yearly_full_release_long_format.csv is a 320-byte stub"))
    items.append(Item(
        "DL-08", "gwa_wind_speed_100m", "ZAF", f"{GWA_CDN}/ZAF_wind-speed_100m.tif",
        "gwa_wind_speed/ZAF/ZAF_wind-speed_100m.tif", LIC_GWA, "needed by the class rule of D-21"))
    return items
