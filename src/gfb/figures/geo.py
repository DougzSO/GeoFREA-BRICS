"""Display geometry: equal-area projection per country (Albers; Russia on a 0-360 longitude axis), decimated rasters, outlines, scale bar and compass."""

from __future__ import annotations

from typing import Tuple

import numpy as np


class GeoInfo:
    """Albers equal-area projection fitted to the extent of the country outline."""

    def __init__(self, settings, iso: str, name: str, padding: float = 0.02):
        import geopandas as gpd
        from pyproj import CRS, Transformer

        g = gpd.read_file(settings.paths.raw_root / "countries_borders" / name / f"gadm41_{iso}_0.shp")
        b = g.total_bounds
        lon = g.geometry.representative_point().x.iloc[0]
        lon0 = float(lon)
        if iso == "RUS":                                                                    # 0-360 display: the central meridian is east of the antimeridian split
            lon0 = 100.0
        lat1, lat2 = b[1] + (b[3] - b[1]) / 6.0, b[3] - (b[3] - b[1]) / 6.0
        self.crs = CRS.from_proj4(f"+proj=aea +lat_1={lat1:.4f} +lat_2={lat2:.4f} +lat_0={(b[1] + b[3]) / 2:.4f} +lon_0={lon0:.4f} +datum=WGS84 +units=m +no_defs")
        self.tf = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self.outline = g.to_crs(self.crs)
        p1 = settings.paths.raw_root / "countries_borders" / name / f"gadm41_{iso}_1.shp"
        try:
            self.admin1 = gpd.read_file(p1).to_crs(self.crs) if p1.is_file() else None
        except Exception:
            self.admin1 = None
        xmin, ymin, xmax, ymax = self.outline.total_bounds
        pad = float(padding) * max(xmax - xmin, ymax - ymin)
        self.extent = (xmin - pad, xmax + pad, ymin - pad, ymax + pad)
        self.iso = iso

    def xy(self, lon, lat):
        return self.tf.transform(np.asarray(lon, dtype=float), np.asarray(lat, dtype=float))


def read_decimated(path, max_side: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Raster block-averaged to at most ``max_side`` pixels on the longest side: (values with NaN for nodata, lon of the columns, lat of the rows)."""
    import rasterio
    from rasterio.enums import Resampling

    with rasterio.open(path) as ds:
        f = max(ds.width, ds.height) / float(max_side)
        h, w = max(1, int(round(ds.height / f))), max(1, int(round(ds.width / f)))
        a = ds.read(1, out_shape=(h, w), resampling=Resampling.average, masked=True).astype(float)
        a = np.ma.filled(a, np.nan)
        t = ds.transform * ds.transform.scale(ds.width / w, ds.height / h)
        cols = t.c + (np.arange(w) + 0.5) * t.a
        rows = t.f + (np.arange(h) + 0.5) * t.e
    return a, cols, rows


def draw_raster(ax, geo: GeoInfo, a: np.ndarray, lon: np.ndarray, lat: np.ndarray, **kw):
    LON, LAT = np.meshgrid(lon, lat)
    X, Y = geo.xy(LON, LAT)
    return ax.pcolormesh(X, Y, np.ma.masked_invalid(a), shading="auto", rasterized=True, **kw)


def frame(ax, geo: GeoInfo, scale_km: float = 0) -> None:
    if getattr(geo, "admin1", None) is not None:
        geo.admin1.boundary.plot(ax=ax, color="#666666", linewidth=0.35, alpha=0.5, zorder=4)
    geo.outline.boundary.plot(ax=ax, color="#333333", linewidth=0.8, zorder=5)
    x0, x1, y0, y1 = geo.extent
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_axis_off()
    if scale_km and scale_km > 0:
        length = float(scale_km)*1000.0
        y = y0 + 0.075*(y1-y0)
        x = x0 + 0.055*(x1-x0)
        ax.plot([x, x+length], [y, y], color="#222222", lw=1.15, zorder=6)
        ax.text(x, y+0.018*(y1-y0), f"{scale_km:,.0f} km", ha="left", va="bottom", fontsize=5.8,
                bbox={"facecolor":"white", "edgecolor":"none", "alpha":0.78, "pad":1.0}, zorder=6)



