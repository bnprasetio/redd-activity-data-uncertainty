"""Earth Engine side of the district run: sampling strata, their areas, a stratified sample
of points to interpret, an independent stand-in label from JRC TMF, and GEDI biomass cells.

Earth Engine returns small tables only; all statistics are computed locally (see
``reddcalc.district``), so the maths is tested without Earth Engine.
"""

import urllib.request
from pathlib import Path
from typing import Dict

import ee

from . import config as C

STRATA_PALETTE = ["d7301f", "fdae61", "1a9850", "e0e0e0"]  # loss, buffer, forest, nonforest


def district(key: str) -> "ee.FeatureCollection":
    spec = C.DISTRICTS[key]
    country = ee.FeatureCollection(C.BOUNDARIES_ID).filter(
        ee.Filter.eq(C.BOUNDARIES_COUNTRY_FIELD, C.BOUNDARIES_COUNTRY))
    fc = country.filter(ee.Filter.inList(C.BOUNDARIES_NAME_FIELD, spec["names"]))
    if fc.size().getInfo() == 0:
        names = sorted(country.aggregate_array(C.BOUNDARIES_NAME_FIELD).getInfo())
        raise ValueError(f"No ADM2 boundary named {spec['names']}. Available names: {names}. "
                         "Add the right spelling to config.DISTRICTS.")
    return fc


def hansen_projection() -> "ee.Projection":
    return ee.Image(C.HANSEN_ID).select("treecover2000").projection()


def _tmf(band: str) -> "ee.Image":
    col = ee.ImageCollection(C.TMF_ID).select(band)
    return col.mosaic().unmask(0).setDefaultProjection(col.first().projection())


def strata_image(start: int, end: int, canopy: int, buffer_px: int,
                 on_grid: bool = True) -> "ee.Image":
    """1 loss, 2 buffer, 3 stable forest, 4 non-forest at the start; masked off land.

    ``on_grid=False`` leaves the image unprojected, for small previews; the statistics and
    the sample always use the Hansen grid, where the buffer is exactly ``buffer_px`` cells.
    """
    h = ee.Image(C.HANSEN_ID)
    proj = hansen_projection()
    tc = h.select("treecover2000")
    ly = h.select("lossyear").unmask(0)
    c0, c1 = start - 2000, end - 2000
    forest_start = tc.gte(canopy).And(ly.eq(0).Or(ly.gte(c0)))
    loss = forest_start.And(ly.gte(c0)).And(ly.lte(c1))
    near = loss.focalMax(radius=buffer_px, kernelType="square", units="pixels")
    buffer = forest_start.And(loss.Not()).And(near)
    strata = (ee.Image.constant(4).where(forest_start, 3).where(buffer, 2).where(loss, 1)
              .updateMask(h.select("datamask").eq(1)))
    strata = strata.rename("stratum").toByte()
    return strata.reproject(proj) if on_grid else strata


def tmf_label(start: int, end: int) -> "ee.Image":
    """Stand-in reference from JRC TMF: 1 deforestation, 2 degradation, 3 stable forest,
    4 not forest at the start. Used only to demonstrate the estimator, never as the
    reference data a methodology asks for."""
    t0 = _tmf(f"Dec{start - 1}")
    t1 = _tmf(f"Dec{end}")
    forest0 = t0.eq(1).Or(t0.eq(2))
    defo = forest0.And(t1.eq(3).Or(t1.eq(4)))
    degr = t0.eq(1).And(t1.eq(2))
    label = (ee.Image.constant(4).where(forest0, 3).where(degr, 2).where(defo, 1))
    return label.rename("tmf_label").toByte()


def stratum_areas(strata, region, proj_info: Dict) -> Dict[int, float]:
    img = ee.Image.pixelArea().divide(1e4).addBands(strata)
    res = img.reduceRegion(
        reducer=ee.Reducer.sum().group(groupField=1, groupName="stratum"),
        geometry=region.geometry(), crs=proj_info["crs"], crsTransform=proj_info["transform"],
        maxPixels=C.MAX_PIXELS, tileScale=4).getInfo()
    return {int(g["stratum"]): float(g["sum"]) for g in res["groups"]}


def annual_loss(start: int, end: int, canopy: int, region, proj_info: Dict) -> Dict[int, float]:
    """Hansen loss area (ha) per year inside forest at the start of the period."""
    h = ee.Image(C.HANSEN_ID)
    ly = h.select("lossyear").unmask(0)
    c0, c1 = start - 2000, end - 2000
    ok = h.select("treecover2000").gte(canopy).And(ly.gte(c0)).And(ly.lte(c1))
    img = ee.Image.pixelArea().divide(1e4).updateMask(ok).addBands(ly.updateMask(ok))
    res = img.reduceRegion(
        reducer=ee.Reducer.sum().group(groupField=1, groupName="lossyear"),
        geometry=region.geometry(), crs=proj_info["crs"], crsTransform=proj_info["transform"],
        maxPixels=C.MAX_PIXELS, tileScale=4).getInfo()
    return {2000 + int(g["lossyear"]): float(g["sum"]) for g in res["groups"]}


def sample_points(strata, label, region, n_h: Dict[int, int], seed: int):
    """Stratified random sample; returns a pandas DataFrame (one row per point)."""
    ly = ee.Image(C.HANSEN_ID).select("lossyear").unmask(0).rename("hansen_lossyear")
    img = strata.addBands(label).addBands(ly)
    classes = sorted(n_h)
    fc = img.stratifiedSample(
        numPoints=0, classBand="stratum", region=region.geometry(),
        projection=hansen_projection(), seed=seed, classValues=classes,
        classPoints=[int(n_h[k]) for k in classes], dropNulls=True, tileScale=4,
        geometries=True)
    fc = fc.map(lambda f: f.set({"lon": f.geometry().coordinates().get(0),
                                 "lat": f.geometry().coordinates().get(1)}))
    return ee.data.computeFeatures({"expression": fc.select(
        ["stratum", "tmf_label", "hansen_lossyear", "lon", "lat"], None, False),
        "fileFormat": "PANDAS_DATAFRAME"})


def gedi_cells(region, start: int, min_qf: int):
    """GEDI L4B cells with the share of each TMF class (December 2020, the middle of the
    GEDI L4B window) inside them; returns a pandas DataFrame."""
    gedi = ee.Image(C.GEDI_ID)
    gproj = gedi.select("MU").projection()
    tmf20 = _tmf("Dec2020")
    classes = {"frac_undisturbed": tmf20.eq(1), "frac_degraded": tmf20.eq(2),
               "frac_deforested": tmf20.eq(3), "frac_regrowth": tmf20.eq(4)}
    fr = [m.unmask(0).rename(k).reduceResolution(ee.Reducer.mean(), maxPixels=4096)
          .reproject(gproj) for k, m in classes.items()]
    img = gedi.select(["MU", "SE", "QF"]).addBands(fr).updateMask(
        gedi.select("QF").gte(min_qf))
    fc = img.sample(region=region.geometry(), projection=gproj, geometries=False,
                    dropNulls=True, tileScale=4)
    return ee.data.computeFeatures({"expression": fc, "fileFormat": "PANDAS_DATAFRAME"})


def strata_preview(strata, region, path, dimensions: int = 1400) -> Path:
    inside = ee.Image().byte().paint(region, 1)
    url = strata.updateMask(inside.eq(1)).getThumbURL({
        "region": region.geometry().bounds(maxError=100), "dimensions": dimensions,
        "format": "png", "min": 1, "max": 4, "palette": STRATA_PALETTE})
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as resp:
        path.write_bytes(resp.read())
    return path
