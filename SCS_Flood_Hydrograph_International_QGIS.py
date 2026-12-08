import os
import re
import csv
import math
import time
import numpy as np

try:
    from qgis.PyQt.QtCore import QCoreApplication, QVariant
    from qgis.core import (QgsProcessing, QgsProcessingAlgorithm, QgsProcessingException,
                           QgsProcessingParameterDefinition, QgsProcessingParameterFeatureSource,
                           QgsProcessingParameterField, QgsProcessingParameterNumber,
                           QgsProcessingParameterEnum, QgsProcessingParameterString,
                           QgsProcessingParameterBoolean, QgsProcessingParameterFile,
                           QgsProcessingParameterFolderDestination, QgsProcessingOutputNumber,
                           QgsDistanceArea, QgsCoordinateTransform, QgsGeometry, QgsFeature,
                           QgsFeatureRequest, QgsFields, QgsField, QgsVectorFileWriter,
                           QgsWkbTypes, QgsProject)
    _ALG_BASE = QgsProcessingAlgorithm
except ImportError:
    _ALG_BASE = object

SUBBASIN = None
CNII_FC = None
CN_FIELD = "CN"
SUBBASIN_WHERE = None
OUTPUT_FOLDER = os.path.join(os.path.expanduser("~"), "SCS_International")
KEEP_INTERSECT_SHP = True
MAKE_PLOTS = True
CN_II_MANUAL = None

BURN_FC = None
BURN_DCN_FIELD = None
BURN_DCN = 10.0
CN_MAX = 98.0

A_KM2 = None
PERIMETER_KM = "-"
Z_MIN_M, Z_MAX_M, Z_MEAN_M, Z_OUT_M = "-", "-", None, None
TOTAL_STREAM_LENGTH_KM = None
L_KM = None
LM_PCT = None
MEAN_BASIN_SLOPE_PCT = None

PRESET = "Custom (international)"

RAIN_SOURCE = "KOUTS"
IDF_FC = None
IDF_FIELDS = dict(lam="λ", beta="β", eta="η", alpha="α", xi="ξ")
ALPHA_IDF = 0.18
XI_IDF = 0.18
LAMBDA_STAR, BETA_STAR, ETA_STAR = 69.521, 0.0244, 0.668
SHERMAN = dict(a=None, m=None, c=None, n=None, unit="minutes")
DDF_FILE = None
DDF_UNITS = "auto"
DDF_VALUES = "auto"
_DDF = None

ARF_METHOD = "GREEK"
ARF_CONST = 1.0
ARF_FILE = None
_ARF_TABLE = None

TC_METHOD = "GIANDOTTI"
TC_USER_H = None
LAG_USER_MIN = None
TC_SCALE_T = True
TC_BASE_T = 5.0
TL_RATIO = 0.6

DUR_RULE = "GREEK"
DUR_FIXED_H = 24.0
STORM_CHOICES_H = [6.0, 12.0, 24.0, 48.0]
STORM_TC_MULT = 3.0
PATTERN = "ALT"
PEAK_POS = 0.50
PATTERN_FILE = None
_USER_PATTERN = None
WORST_PROFILE_FOR_T = 1000.0

T_LIST = [50.0, 100.0, 1000.0]
DESIGN_T = 100.0
AMC_LIST = ["I", "II", "III"]
DESIGN_AMC = "II"
DT_MIN = 5.0
DT_HOURS = DT_MIN / 60.0
PRF = 484.0

STINY = None

SCS_DUH_484 = [
    (0.0, 0.000), (0.1, 0.030), (0.2, 0.100), (0.3, 0.190), (0.4, 0.310),
    (0.5, 0.470), (0.6, 0.660), (0.7, 0.820), (0.8, 0.930), (0.9, 0.990),
    (1.0, 1.000), (1.1, 0.990), (1.2, 0.930), (1.3, 0.860), (1.4, 0.780),
    (1.5, 0.680), (1.6, 0.560), (1.7, 0.460), (1.8, 0.390), (1.9, 0.330),
    (2.0, 0.280), (2.2, 0.207), (2.4, 0.147), (2.6, 0.107), (2.8, 0.077),
    (3.0, 0.055), (3.2, 0.040), (3.4, 0.029), (3.6, 0.021), (3.8, 0.015),
    (4.0, 0.011), (4.5, 0.005), (5.0, 0.000),
]

NRCS_HOURS = [0, 2, 4, 6, 7, 8, 8.5, 9, 9.5, 9.75, 10, 10.5, 11, 11.5, 11.75,
              12, 12.5, 13, 13.5, 14, 16, 20, 24]
NRCS_TYPES = {
    "NRCS_I":   [0, .035, .076, .125, .156, .194, .219, .254, .303, .362, .515, .583,
                 .624, .654, .669, .682, .706, .727, .748, .767, .830, .926, 1.0],
    "NRCS_IA":  [0, .050, .116, .206, .268, .425, .480, .520, .550, .564, .577, .601,
                 .624, .645, .655, .664, .683, .701, .719, .736, .800, .906, 1.0],
    "NRCS_II":  [0, .022, .048, .080, .098, .120, .133, .147, .163, .172, .181, .204,
                 .235, .283, .357, .663, .735, .772, .799, .820, .880, .952, 1.0],
    "NRCS_III": [0, .020, .043, .072, .089, .115, .130, .148, .167, .178, .189, .216,
                 .250, .298, .339, .500, .702, .751, .785, .811, .886, .957, 1.0],
}

STINY_PN_TABLE = [(5, 15, 20), (16, 25, 25), (26, 35, 30), (36, 45, 35),
                  (46, 55, 40), (56, 65, 45)]

PATTERN_NAMES = {"ALT": "alternating block", "WORST": "worst profile",
                 "NRCS_I": "NRCS Type I", "NRCS_IA": "NRCS Type IA",
                 "NRCS_II": "NRCS Type II", "NRCS_III": "NRCS Type III",
                 "USER": "user pattern"}
_WARNED = set()


def _warn_once(key, text):
    if key not in _WARNED:
        _WARNED.add(key)
        _msg("WARNING: " + text)


def _writable(path):
    try:
        with open(path, "ab"):
            pass
        return path
    except OSError as e:
        root, ext = os.path.splitext(path)
        alt = f"{root}_{time.strftime('%H%M%S')}{ext}"
        _msg(f"WARNING: cannot write {os.path.basename(path)} ({e.strerror}). "
             f"It is probably open in another program; writing {os.path.basename(alt)} instead.")
        return alt


def save_csv(path, header, rows):
    path = _writable(path)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(header)
        for r in rows:
            w.writerow([_fmt(v) for v in r])


def _fmt(v):
    if isinstance(v, (bool, np.bool_)):
        return v
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if v != v:
            return ""
        a = abs(v)
        dec = 3 if a >= 1000 else 4 if a >= 1 else 6
        return f"{v:.{dec}f}".rstrip("0").rstrip(".").replace(".", ",") or "0"
    if isinstance(v, np.integer):
        return int(v)
    return v


def trapz_integral(y, x):
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    return float(np.sum((y[1:] + y[:-1]) / 2.0 * (x[1:] - x[:-1])))


def _split_line(line):
    if ";" in line:
        cells, dec_comma = line.split(";"), True
    elif "\t" in line:
        cells, dec_comma = line.split("\t"), True
    else:
        cells, dec_comma = line.split(","), False
    cells = [c.strip().strip('"').strip() for c in cells]
    while cells and cells[-1] == "":
        cells.pop()
    if dec_comma:
        cells = [c.replace(",", ".") for c in cells]
    return cells


def _num(cell):
    try:
        return float(cell)
    except (TypeError, ValueError):
        return None


def read_two_columns(path, what):
    if not path or not os.path.exists(path):
        raise RuntimeError(f"{what}: file not found: {path}")
    out = []
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            c = _split_line(line)
            if len(c) >= 2 and _num(c[0]) is not None and _num(c[1]) is not None:
                out.append((_num(c[0]), _num(c[1])))
    if len(out) < 2:
        raise RuntimeError(f"{what}: at least 2 numeric rows (x;y) are needed in {path}.")
    return out


_DUR_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*-?\s*([A-Za-z]*)\s*:?\s*$")


def parse_duration_h(cell, bare_in_hours=False):
    m = _DUR_RE.match(cell or "")
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    if u == "":
        return v if bare_in_hours else v / 60.0
    if u in ("min", "mins", "minute", "minutes", "m", "mn"):
        return v / 60.0
    if u in ("h", "hr", "hrs", "hour", "hours"):
        return v
    if u in ("d", "day", "days"):
        return v * 24.0
    return None


def load_ddf(path, units="auto", values="auto"):
    if not path or not os.path.exists(path):
        raise RuntimeError(f"Depth-duration-frequency table not found: {path}")
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.read().splitlines()
    head = " ".join(lines[:20]).lower()
    if units == "auto":
        if re.search(r"\(\s*in(ch|ches)?\b|inches", head):
            units = "in"
        elif re.search(r"\(\s*mm\b|millimet", head):
            units = "mm"
        else:
            units = "mm"
            _warn_once("ddf_units", "DDF table units not found in the file header: mm assumed.")
    if values == "auto":
        values = "intensity" if "intensity" in head else "depth"
    if "aep" in head and "ari" not in head:
        _warn_once("ddf_aep", "The table looks like an AEP table; the header values are "
                              "read as return periods in years. Prefer the ARI (years) table.")

    t_vals, durs, rows, started, bare_h = None, [], [], False, False
    for line in lines:
        c = _split_line(line)
        if not c:
            if started:
                break
            continue
        if t_vals is None or not started:
            nums = [_num(x) for x in c[1:]]
            if len(c) >= 3 and parse_duration_h(c[0]) is None and nums and \
                    all(v is not None and v > 0 for v in nums):
                t_vals = nums
                bare_h = bool(re.search(r"\bh(ou)?rs?\b|\(h\)", c[0].lower()))
                continue
        if t_vals is None:
            continue
        d = parse_duration_h(c[0], bare_h)
        nums = [_num(x) for x in c[1:1 + len(t_vals)]]
        if d is not None and len(nums) == len(t_vals) and all(v is not None for v in nums):
            durs.append(d)
            rows.append(nums)
            started = True
        elif started:
            break
    if t_vals is None or len(durs) < 2:
        raise RuntimeError("Could not read the depth-duration-frequency table: expected a header "
                           "row of return periods and at least 2 rows of durations.")
    order = np.argsort(durs)
    durs = np.array(durs, dtype=float)[order]
    tab = np.array(rows, dtype=float)[order]
    t_order = np.argsort(t_vals)
    t_arr = np.array(t_vals, dtype=float)[t_order]
    tab = tab[:, t_order]
    if units == "in":
        tab = tab * 25.4
    if values == "intensity":
        tab = tab * durs[:, None]
    if np.any(tab <= 0):
        raise RuntimeError("The DDF table has zero or negative depths.")
    if np.any(np.diff(tab, axis=0) < -1e-9):
        _warn_once("ddf_mono", "Depth decreases with duration somewhere in the DDF table.")
    _msg(f"[Rain] DDF table: {len(durs)} durations ({durs[0] * 60:.0f} min - {durs[-1]:.1f} h), "
         f"T = {', '.join(f'{t:g}' for t in t_arr)} years, units {units}, values {values}.")
    return dict(d=durs, T=t_arr, H=tab, units=units, values=values, file=path)


def _ddf_depth(t_years, d_hours):
    tb = _DDF
    D, T, H = tb["d"], tb["T"], tb["H"]
    if d_hours > D[-1] * 1.0001:
        raise RuntimeError(f"Duration {d_hours:.2f} h is longer than the longest duration in "
                           f"the DDF table ({D[-1]:.2f} h).")
    if t_years < T[0] * 0.9999 or t_years > T[-1] * 1.0001:
        raise RuntimeError(f"Return period T = {t_years:g} is outside the DDF table "
                           f"({T[0]:g}-{T[-1]:g} years).")
    lnD, lnd = np.log(D), math.log(d_hours)
    col = np.empty(len(T))
    for j in range(len(T)):
        lnH = np.log(H[:, j])
        if lnd < lnD[0]:
            _warn_once("ddf_short", f"Durations shorter than {D[0] * 60:.0f} min are "
                                    "extrapolated log-log from the first two table durations.")
            s = (lnH[1] - lnH[0]) / (lnD[1] - lnD[0])
            col[j] = lnH[0] + s * (lnd - lnD[0])
        else:
            col[j] = np.interp(lnd, lnD, lnH)
    if len(T) == 1:
        return float(math.exp(col[0]))
    return float(np.interp(math.log(t_years), np.log(T), np.exp(col)))


def point_depth(t_years, d_hours):
    if RAIN_SOURCE == "KOUTS":
        if t_years <= BETA_STAR:
            raise RuntimeError(f"T={t_years} <= beta*={BETA_STAR}.")
        i = (LAMBDA_STAR * ((t_years / BETA_STAR) ** XI_IDF - 1.0)
             / (1.0 + d_hours / ALPHA_IDF) ** ETA_STAR)
        return i * d_hours
    if RAIN_SOURCE == "SHERMAN":
        s = SHERMAN
        d_u = d_hours * 60.0 if s["unit"] == "minutes" else d_hours
        i = s["a"] * t_years ** s["m"] / (d_u + s["c"]) ** s["n"]
        return i * d_hours
    if RAIN_SOURCE == "TABLE":
        return _ddf_depth(t_years, d_hours)
    raise RuntimeError(f"Unknown rainfall source {RAIN_SOURCE}")


def idf_intensity(t_years, d_hours):
    return point_depth(t_years, d_hours) / d_hours


def areal_reduction_factor(a_km2, d_hours):
    m = ARF_METHOD
    if m == "NONE":
        return 1.0
    if m == "GREEK":
        raw = 1.0 - 0.048 * a_km2 ** (0.36 - 0.01 * math.log(a_km2)) / d_hours ** 0.35
        return max(raw, 0.25)
    if m == "US_LS":
        a_mi2 = a_km2 / 2.589988
        t = max(d_hours, 0.5)
        e = 1.1 * t ** 0.25
        return 1.0 - math.exp(-e) + math.exp(-e - 0.01 * a_mi2)
    if m == "UK_FSR":
        la = math.log(a_km2)
        a = 0.40 - 0.0208 * math.log(4.6 - la) if a_km2 <= 20.0 else 0.40 - 0.00382 * (4.6 - la) ** 2
        b = 0.0394 * a_km2 ** 0.354
        return min(max(1.0 - b * d_hours ** (-a), 0.0), 1.0)
    if m == "CONST":
        return ARF_CONST
    if m == "TABLE":
        x = np.log([p[0] / 60.0 for p in _ARF_TABLE])
        y = [p[1] for p in _ARF_TABLE]
        return float(np.interp(math.log(d_hours), x, y))
    raise RuntimeError(f"Unknown ARF method {m}")


def areal_depth(t_years, d_hours, a_km2):
    return areal_reduction_factor(a_km2, d_hours) * point_depth(t_years, d_hours)


def parse_cn_value(cn_raw):
    if cn_raw is None:
        return None, False
    if isinstance(cn_raw, (int, float)):
        return float(cn_raw), False
    text = str(cn_raw).strip().replace(",", ".")
    if not text:
        return None, False
    try:
        return float(text), False
    except ValueError:
        pass
    parts = re.split(r"[-–]", text)
    if len(parts) == 2:
        try:
            return (float(parts[0]) + float(parts[1])) / 2.0, True
        except ValueError:
            pass
    return None, False


_FEEDBACK = None
_CONTEXT = None


def _val(v):
    if v is None:
        return None
    try:
        if v.isNull():
            return None
    except AttributeError:
        pass
    return v


def _src_name(src):
    try:
        return src.sourceName()
    except Exception:
        return str(src)


def _tctx():
    if _CONTEXT is not None:
        return _CONTEXT.transformContext()
    return QgsProject.instance().transformContext()


def _area_calc(crs):
    da = QgsDistanceArea()
    da.setSourceCrs(crs, _tctx())
    da.setEllipsoid(crs.ellipsoidAcronym() or "EPSG:7019")
    return da


def _geom_km2(geom, da):
    if geom is None or geom.isNull() or geom.isEmpty():
        return 0.0
    return da.measureArea(geom) / 1e6


def _features(src, where=None):
    req = QgsFeatureRequest()
    if where:
        req.setFilterExpression(where)
    for f in src.getFeatures(req):
        if _FEEDBACK is not None and _FEEDBACK.isCanceled():
            raise RuntimeError("Cancelled by the user.")
        yield f


def _geodesic_km2(src, where=None):
    da = _area_calc(src.sourceCrs())
    return sum(_geom_km2(f.geometry(), da) for f in _features(src, where) if f.hasGeometry())


def _find_field(src, name):
    if not name:
        return None
    fields = src.fields()
    i = fields.lookupField(name)
    return fields.at(i) if i >= 0 else None


def _field_names(src):
    return [f.name() for f in src.fields()]


def _check_sr(src_a, src_b):
    sr_a, sr_b = src_a.sourceCrs(), src_b.sourceCrs()
    _msg(f"[GIS] Coordinate system: {_src_name(src_a)} = {sr_a.authid()} {sr_a.description()}, "
         f"{_src_name(src_b)} = {sr_b.authid()} {sr_b.description()}")
    if sr_a != sr_b:
        _msg(f"WARNING: different coordinate systems. {_src_name(src_a)} is projected to the "
             f"system of {_src_name(src_b)}; check the intersection on the map.")


def _transform(src, crs):
    if not src.sourceCrs().isValid() or not crs.isValid() or src.sourceCrs() == crs:
        return None
    return QgsCoordinateTransform(src.sourceCrs(), crs, _tctx())


def _valid(g):
    if g is None or g.isNull() or g.isEmpty():
        return None
    if not g.isGeosValid():
        g = g.makeValid()
    return g


def _polygons_only(g):
    if g is None or g.isNull() or g.isEmpty():
        return None
    if g.type() != QgsWkbTypes.PolygonGeometry:
        g = g.convertToType(QgsWkbTypes.PolygonGeometry, True)
        if g is None or g.isNull() or g.isEmpty():
            return None
    return g


def _basin_union(subbasin_src, crs, where=None):
    xf = _transform(subbasin_src, crs)
    geoms = []
    for f in _features(subbasin_src, where):
        g = _valid(QgsGeometry(f.geometry())) if f.hasGeometry() else None
        if g is None:
            continue
        if xf is not None:
            g.transform(xf)
        geoms.append(g)
    if not geoms:
        return None, 0
    return _valid(QgsGeometry.unaryUnion(geoms)), len(geoms)


def _intersect(src, basin_geom):
    out = []
    req = QgsFeatureRequest().setFilterRect(basin_geom.boundingBox())
    eng = QgsGeometry.createGeometryEngine(basin_geom.constGet())
    eng.prepareGeometry()
    for f in src.getFeatures(req):
        if _FEEDBACK is not None and _FEEDBACK.isCanceled():
            raise RuntimeError("Cancelled by the user.")
        g = _valid(QgsGeometry(f.geometry())) if f.hasGeometry() else None
        if g is None or not eng.intersects(g.constGet()):
            continue
        piece = _polygons_only(g.intersection(basin_geom))
        if piece is not None:
            out.append((f, piece))
    return out


def _write_shp(path, src, pieces, area_field="Area_km2"):
    fields = QgsFields(src.fields())
    add_area = fields.lookupField(area_field) < 0
    if add_area:
        fields.append(QgsField(area_field, QVariant.Double, "double", 20, 6))
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "ESRI Shapefile"
    opts.fileEncoding = "UTF-8"
    w = QgsVectorFileWriter.create(path, fields, QgsWkbTypes.MultiPolygon, src.sourceCrs(),
                                   _tctx(), opts)
    if w.hasError() != QgsVectorFileWriter.NoError:
        err = w.errorMessage()
        del w
        _msg(f"WARNING: cannot write {os.path.basename(path)} ({err}). "
             "It is probably open in another program.")
        return False
    for f, g, a in pieces:
        nf = QgsFeature(fields)
        attrs = list(f.attributes())
        if add_area:
            attrs.append(a)
        nf.setAttributes(attrs)
        mg = QgsGeometry(g)
        mg.convertToMultiType()
        nf.setGeometry(mg)
        w.addFeature(nf)
    del w
    return True


def compute_weighted_cn(cnii_src, subbasin_src, output_folder, cn_field=CN_FIELD):
    for name, src in {"Watershed": subbasin_src, "CN": cnii_src}.items():
        if src is None:
            raise RuntimeError(f"Not found: {name}")
    fld = _find_field(cnii_src, cn_field)
    if fld is None:
        raise RuntimeError(f"Field '{cn_field}' does not exist in {_src_name(cnii_src)}. Fields: "
                           f"{_field_names(cnii_src)}")
    _msg(f"[CN] CN field: '{fld.name()}' ({fld.typeName()})")
    _check_sr(subbasin_src, cnii_src)

    crs = cnii_src.sourceCrs()
    basin, n_basin = _basin_union(subbasin_src, crs, SUBBASIN_WHERE)
    if n_basin == 0 or basin is None:
        raise RuntimeError(f"No sub-basin matches SUBBASIN_WHERE = {SUBBASIN_WHERE!r}.")
    if n_basin > 1:
        _msg(f"WARNING: the watershed layer has {n_basin} polygons and they are computed "
             "TOGETHER. To compute one sub-basin, select it first and tick "
             "'Selected features only'.")

    basin_km2 = _geodesic_km2(subbasin_src, SUBBASIN_WHERE)
    diff_pct = (basin_km2 - A_KM2) / A_KM2 * 100.0
    _msg(f"[CN] Watershed area from GIS = {basin_km2:.3f} km2 "
         f"(A = {A_KM2:.3f}, difference {diff_pct:+.1f} %)")
    if abs(diff_pct) > 2.0:
        _msg("WARNING: area A differs by more than 2 % from the watershed boundary in GIS.")

    da = _area_calc(crs)
    i_cn = cnii_src.fields().lookupField(fld.name())
    pieces = []
    sum_cn_a = sum_a = 0.0
    n_bad = n_rng = 0
    for f, g in _intersect(cnii_src, basin):
        a = _geom_km2(g, da)
        pieces.append((f, g, a))
        cn, was_range = parse_cn_value(_val(f.attributes()[i_cn]))
        if cn is None or a <= 0:
            n_bad += cn is None
            continue
        n_rng += was_range
        sum_cn_a += cn * a
        sum_a += a
    if sum_a <= 0:
        raise RuntimeError("No valid CN polygons found in the watershed.")
    if n_rng:
        _msg(f"[CN] {n_rng} polygons had CN as a range (e.g. \"40-45\"): the mean was used.")
    if n_bad:
        _msg(f"WARNING: {n_bad} polygons with unreadable CN were ignored.")
    cover = sum_a / basin_km2 * 100.0
    _msg(f"[CN] Area of CN polygons inside the watershed = {cover:.1f} % of the watershed")
    if cover < 98.0:
        _msg("WARNING: CN does not cover the whole watershed (gaps); CN is weighted only "
             "over the covered part.")
    elif cover > 102.0:
        _msg("WARNING: CN polygons OVERLAP (sum > 100 %) and some areas are counted twice.")
    cn_ii = sum_cn_a / sum_a

    if KEEP_INTERSECT_SHP:
        _write_shp(os.path.join(output_folder, "CN_Subbasin.shp"), cnii_src, pieces)

    burned_km2 = 0.0
    if BURN_FC is not None:
        i_b = None
        if BURN_DCN_FIELD:
            f_b = _find_field(BURN_FC, BURN_DCN_FIELD)
            if f_b is None:
                raise RuntimeError(f"Field '{BURN_DCN_FIELD}' not found in the burned-area layer.")
            i_b = BURN_FC.fields().lookupField(f_b.name())
        xf = _transform(BURN_FC, crs)
        burns = []
        for bf in _features(BURN_FC):
            bg = _valid(QgsGeometry(bf.geometry())) if bf.hasGeometry() else None
            if bg is None:
                continue
            if xf is not None:
                bg.transform(xf)
            raw = _val(bf.attributes()[i_b]) if i_b is not None else None
            burns.append((bg, raw))
        add = 0.0
        for f, g, _a in pieces:
            cn, _ = parse_cn_value(_val(f.attributes()[i_cn]))
            for bg, raw in burns:
                if not g.boundingBox().intersects(bg.boundingBox()) or not g.intersects(bg):
                    continue
                a = _geom_km2(_polygons_only(g.intersection(bg)), da)
                if cn is None or a <= 0:
                    continue
                dcn = float(raw) if BURN_DCN_FIELD and raw is not None else BURN_DCN
                add += (min(cn + dcn, CN_MAX) - cn) * a
                burned_km2 += a
        cn_post = (sum_cn_a + add) / sum_a
        _msg(f"[CN] Burned area {burned_km2:.3f} km2 ({burned_km2 / sum_a * 100:.1f} %): "
             f"CNII {cn_ii:.2f} -> {cn_post:.2f}")
        cn_ii = cn_post
    return cn_ii, basin_km2, cover, burned_km2


def idf_params_from_gis(idf_src, subbasin_src):
    names = {k: _find_field(idf_src, v) if v else None for k, v in IDF_FIELDS.items()}
    missing = [IDF_FIELDS[k] for k in ("lam", "beta", "eta") if names[k] is None]
    if missing:
        raise RuntimeError(f"Fields {missing} are missing from {_src_name(idf_src)}. Fields: "
                           f"{_field_names(idf_src)}")
    crs = idf_src.sourceCrs()
    basin, _n = _basin_union(subbasin_src, crs, SUBBASIN_WHERE)
    if basin is None:
        raise RuntimeError("No IDF polygon intersects the watershed.")
    da = _area_calc(crs)
    keys = [k for k in ("lam", "beta", "eta", "alpha", "xi") if names[k] is not None]
    idx = [idf_src.fields().lookupField(names[k].name()) for k in keys]
    rows, tot = [], 0.0
    for f, g in _intersect(idf_src, basin):
        a = _geom_km2(g, da)
        if a <= 0:
            continue
        vals = [_val(f.attributes()[i]) for i in idx]
        if any(x is None for x in vals):
            raise RuntimeError(f"IDF polygon {f.id()} has an empty value in {[names[k].name() for k in keys]}.")
        rows.append(dict(zip(keys, map(float, vals)), area=a))
        tot += a
    if tot <= 0:
        raise RuntimeError("No IDF polygon intersects the watershed.")
    for r in rows:
        r["fraction"] = r["area"] / tot
        for k, ref in (("alpha", ALPHA_IDF), ("xi", XI_IDF)):
            if k in r and abs(r[k] - ref) > 1e-3:
                _warn_once("idf_" + k, f"IDF polygon with {k} = {r[k]} instead of {ref}; "
                                       f"the value {ref} from the dialog is used.")
    lam = sum(r["fraction"] * r["lam"] for r in rows)
    beta = sum(r["fraction"] * r["beta"] for r in rows)
    eta = sum(r["fraction"] * r["eta"] for r in rows)
    return lam, beta, eta, rows


def cn_for_amc(cn_ii, amc):
    if amc == "I":
        return 0.42 * cn_ii / (1.0 - 0.0058 * cn_ii)
    if amc == "III":
        return 2.3 * cn_ii / (1.0 + 0.013 * cn_ii)
    return cn_ii


def scs_cn_losses(cn):
    if not (0 < cn <= 100):
        raise RuntimeError(f"Invalid CN: {cn}")
    s = 25400.0 / cn - 254.0
    return s, 0.2 * s


def effective_rainfall(depths, ia_mm, s_mm):
    p_cum = np.cumsum(depths)
    pe_cum = np.where(p_cum > ia_mm, (p_cum - ia_mm) ** 2 / (p_cum - ia_mm + s_mm), 0.0)
    d_pe = np.diff(np.concatenate([[0.0], pe_cum]))
    return p_cum, pe_cum, np.maximum(d_pe, 0.0)


TC_NAMES = {"GIANDOTTI": "Giandotti", "KIRPICH": "Kirpich (1940)",
            "NRCS_LAG": "NRCS lag equation (NEH 630 Ch.15)", "TEMEZ": "Temez",
            "USER_TC": "user-specified tc", "USER_LAG": "user-specified lag time"}


def giandotti_tc(a_km2, l_km, z_mean, z_out):
    dh = z_mean - z_out
    if dh <= 0:
        raise RuntimeError("Hmean - Hout <= 0 in the Giandotti formula.")
    return (4.0 * math.sqrt(a_km2) + 1.5 * l_km) / (0.8 * math.sqrt(dh))


def kirpich_tc(l_km, s_pct):
    return 0.0195 * (l_km * 1000.0) ** 0.77 * (s_pct / 100.0) ** -0.385 / 60.0


def temez_tc(l_km, s_pct):
    return 0.3 * (l_km / (s_pct / 100.0) ** 0.25) ** 0.76


def nrcs_lag_tc(l_km, y_pct, cn):
    l_ft = l_km * 3280.84
    s_in = 1000.0 / cn - 10.0
    lag = l_ft ** 0.8 * (s_in + 1.0) ** 0.7 / (1900.0 * y_pct ** 0.5)
    if not (50 <= cn <= 95):
        _warn_once("nrcs_cn", f"NRCS lag equation: CN = {cn:.1f} is outside 50-95 [NEH15].")
    return lag / 0.6


def base_tc(cn_ii):
    m = TC_METHOD
    if m == "GIANDOTTI":
        return giandotti_tc(A_KM2, L_KM, Z_MEAN_M, Z_OUT_M)
    if m == "KIRPICH":
        return kirpich_tc(L_KM, LM_PCT)
    if m == "TEMEZ":
        return temez_tc(L_KM, LM_PCT)
    if m == "NRCS_LAG":
        return nrcs_lag_tc(L_KM, MEAN_BASIN_SLOPE_PCT, cn_ii)
    if m == "USER_TC":
        return float(TC_USER_H)
    if m == "USER_LAG":
        return float(LAG_USER_MIN) / 60.0 / TL_RATIO
    raise RuntimeError(f"Unknown tc method {m}")


def tc_for_t(tc0, t_years):
    if not TC_SCALE_T:
        return tc0
    return tc0 * math.sqrt(idf_intensity(TC_BASE_T, tc0) / idf_intensity(t_years, tc0))


def check_time_step(t_years, tc_t, tl, tp):
    msgs = []
    if DT_HOURS >= 0.30 * tl:
        msgs.append(f"dt >= 0.30*tL = {0.30 * tl * 60:.1f} min (FRMP EL09 D4 p.49)")
    if DT_HOURS > tc_t / 3.0:
        msgs.append(f"dt > tc/3 = {tc_t / 3.0 * 60:.1f} min")
    if DT_HOURS > tp / 3.0:
        msgs.append(f"dt > Tp/3 = {tp / 3.0 * 60:.1f} min")
    for m in msgs:
        _msg(f"WARNING (T={t_years:g}): {m} -- reduce the time step.")
    return not msgs


def storm_duration(tc0):
    if PATTERN.startswith("NRCS"):
        if DUR_RULE != "FIXED" or abs(DUR_FIXED_H - 24.0) > 1e-9:
            _msg("[Storm] NRCS distributions are always 24 h [NEH 630 Ch.4]: D = 24 h.")
        return 24.0
    if DUR_RULE == "FIXED":
        d = float(DUR_FIXED_H)
        if d < tc0:
            _msg(f"WARNING: storm duration {d:g} h is shorter than tc = {tc0:.2f} h.")
        return d
    need = STORM_TC_MULT * tc0
    for d in STORM_CHOICES_H:
        if d >= need:
            return d
    return STORM_CHOICES_H[-1]


def scs_unit_hydrograph(a_km2, tp_hours, duh, dt_hours):
    qp = 2.08 * a_km2 / tp_hours
    td = np.array([a for a, _ in duh])
    qd = np.array([b for _, b in duh])
    n = int(math.ceil(td[-1] * tp_hours / dt_hours)) + 1
    t = np.arange(n) * dt_hours
    u = np.interp(t / tp_hours, td, qd, left=0.0, right=0.0) * qp
    vol = u.sum() * dt_hours * 3600.0
    target = a_km2 * 1e6 * 0.01
    err = (vol - target) / target * 100.0
    if vol > 0:
        u = u * target / vol
    return qp, t, u, err


def _n_steps(d_storm, dt):
    n = int(round(d_storm / dt))
    if abs(n * dt - d_storm) > 1e-6:
        _warn_once("dur_dt", f"Storm duration {d_storm:g} h is not a multiple of dt; "
                             f"{n * dt:g} h is used.")
    return n


def design_blocks(t_years, d_storm, dt, a_km2):
    n = _n_steps(d_storm, dt)
    cum = np.array([0.0] + [areal_depth(t_years, k * dt, a_km2) for k in range(1, n + 1)])
    inc = np.diff(cum)
    if np.any(inc < -1e-9):
        _warn_once("neg_inc", "negative incremental depth (areal reduction or table "
                              "interpolation grows faster than depth); set to 0.")
    return np.sort(np.maximum(inc, 0.0))[::-1]


def arrange_alternating(blocks, peak_pos=0.5):
    n = len(blocks)
    c = min(int(math.floor(peak_pos * n)), n - 1)
    order = [c]
    k = 1
    while len(order) < n:
        for pos in (c + k, c - k):
            if 0 <= pos < n and len(order) < n:
                order.append(pos)
        k += 1
    out = np.zeros(n)
    for b, pos in zip(blocks, order):
        out[pos] = b
    return out


def arrange_worst_profile(blocks, uh):
    n = len(blocks)
    u = np.zeros(n)
    m = min(n, len(uh))
    u[:m] = uh[:m]
    lags = np.argsort(-u, kind="stable")
    by_lag = np.zeros(n)
    by_lag[lags] = blocks
    return by_lag[::-1]


def pattern_hyetograph(t_years, d_storm, dt, a_km2, frac_t, frac_p):
    n = _n_steps(d_storm, dt)
    total = areal_depth(t_years, n * dt, a_km2)
    x = np.arange(n + 1) / float(n)
    cum = np.interp(x, frac_t, frac_p) * total
    return np.maximum(np.diff(cum), 0.0)


def make_hyetograph(t_years, d_storm, uh):
    if WORST_PROFILE_FOR_T and t_years >= WORST_PROFILE_FOR_T:
        return arrange_worst_profile(design_blocks(t_years, d_storm, DT_HOURS, A_KM2), uh), \
            PATTERN_NAMES["WORST"]
    if PATTERN == "ALT":
        return arrange_alternating(design_blocks(t_years, d_storm, DT_HOURS, A_KM2), PEAK_POS), \
            f"alternating block, peak {PEAK_POS * 100:.0f} %"
    if PATTERN == "WORST":
        return arrange_worst_profile(design_blocks(t_years, d_storm, DT_HOURS, A_KM2), uh), \
            PATTERN_NAMES["WORST"]
    if PATTERN in NRCS_TYPES:
        ft = np.array(NRCS_HOURS, dtype=float) / 24.0
        fp = np.array(NRCS_TYPES[PATTERN], dtype=float)
        return pattern_hyetograph(t_years, 24.0, DT_HOURS, A_KM2, ft, fp), PATTERN_NAMES[PATTERN]
    if PATTERN == "USER":
        ft, fp = _USER_PATTERN
        return pattern_hyetograph(t_years, d_storm, DT_HOURS, A_KM2, ft, fp), PATTERN_NAMES["USER"]
    raise RuntimeError(f"Unknown pattern {PATTERN}")


def load_user_pattern(path):
    pts = sorted(read_two_columns(path, "Storm pattern"))
    t = np.array([p[0] for p in pts], dtype=float)
    p = np.array([p[1] for p in pts], dtype=float)
    if t.max() > 1.5:
        t = t / t.max()
    if p.max() > 1.5:
        p = p / 100.0
    if t[0] > 0:
        t, p = np.concatenate([[0.0], t]), np.concatenate([[0.0], p])
    if np.any(np.diff(p) < -1e-9):
        raise RuntimeError("Storm pattern: the cumulative depth fraction must not decrease.")
    p = (p - p[0]) / (p[-1] - p[0])
    return t / t[-1], p


def idf_consistency(depths, t_years, dt, a_km2):
    rows = []
    cs = np.concatenate([[0.0], np.cumsum(depths)])
    for d_min in (5, 10, 15, 30, 60, 120, 180, 360, 720, 1440):
        k = int(round(d_min / 60.0 / dt))
        if k < 1 or k > len(depths) or abs(k * dt * 60.0 - d_min) > 1e-6:
            continue
        hmax = float(np.max(cs[k:] - cs[:-k]))
        try:
            hidf = areal_depth(t_years, k * dt, a_km2)
        except RuntimeError:
            continue
        rows.append((d_min, hmax, hidf, (hmax - hidf) / hidf * 100.0))
    return rows


def convolve(d_pe_mm, uh, dt):
    q = np.convolve(np.asarray(d_pe_mm) / 10.0, uh)
    return np.arange(len(q)) * dt, q


def stiny_sediment(q_max):
    if not STINY:
        return None
    pn = STINY.get("pn_pct")
    if pn is None:
        if MEAN_BASIN_SLOPE_PCT is None:
            _msg("WARNING: sediment discharge needs Pn or mean watershed slope -- skipped.")
            return None
        j = MEAN_BASIN_SLOPE_PCT
        pn = next((v for lo, hi, v in STINY_PN_TABLE if lo <= round(j) <= hi),
                  STINY_PN_TABLE[-1][2] if j > 65 else STINY_PN_TABLE[0][2])
    g = pn * STINY["m"] / (STINY["gamma_n"] * (100.0 - pn)) * q_max
    return pn, g, q_max + g


def make_plots(out, dsg, scen, uh_t, uh_q, duh, idf_rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Patch
        from matplotlib.lines import Line2D
    except ImportError:
        _msg("WARNING: matplotlib not available -- charts skipped.")
        return []
    RAIN, LOSS, PE, Q, PEAK, GRID = "#4C72B0", "#C44E52", "#DD8452", "#4C72B0", "#C44E52", "#DDDDDD"
    saved = []
    dt = DT_HOURS
    tr = np.arange(len(dsg["P"])) * dt
    T = dsg["T"]

    def _clean(ax):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    def _save(fig, name):
        for ax in fig.axes:
            if ax.get_xscale() == "linear":
                ax.margins(x=0)
                ax.set_xlim(left=0)
            y0, y1 = ax.get_ylim()
            if ax.get_yscale() == "linear" and y0 < y1:
                ax.set_ylim(bottom=0)
        p = _writable(os.path.join(out, name))
        fig.savefig(p, dpi=150, bbox_inches="tight")
        plt.close(fig)
        saved.append(p)

    def _durations_ok(ds):
        ok = []
        for d in ds:
            try:
                point_depth(T, d)
                ok.append(d)
            except RuntimeError:
                pass
        return np.array(ok)

    fig, (ax_p, ax_q) = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True,
                                     gridspec_kw={"height_ratios": [1, 1.3], "hspace": 0.08})
    loss = np.maximum(dsg["P"] - dsg["dPe"], 0.0)
    ax_p.bar(tr, dsg["P"], width=dt * 0.9, color=RAIN, align="edge", zorder=2)
    ax_p.bar(tr, loss, width=dt * 0.9, color=LOSS, align="edge", zorder=3)
    ax_p.set_ylim(max(dsg["P"]) * 1.35, 0)
    ax_p.set_ylabel(f"Rainfall\n(mm / {DT_MIN:g} min)")
    ax_p.grid(axis="y", color=GRID, lw=0.6)
    _clean(ax_p)
    ax_q.plot(dsg["t"], dsg["Q"], color=Q, lw=2.2)
    ax_q.plot(dsg["tq"], dsg["Qmax"], "o", color=PEAK, ms=7)
    ax_q.annotate(f"Qmax = {dsg['Qmax']:.2f} m3/s\n(t = {dsg['tq']:.2f} h)",
                  xy=(dsg["tq"], dsg["Qmax"]), xytext=(10, 10),
                  textcoords="offset points", fontsize=9, color=PEAK)
    ax_q.set_ylim(0, dsg["Qmax"] * 1.15)
    ax_q.set_xlabel("Time (h)")
    ax_q.set_ylabel("Discharge Q (m3/s)")
    ax_q.grid(axis="y", color=GRID, lw=0.6)
    _clean(ax_q)
    fig.suptitle(f"Hyetograph ({dsg['hyeto']}) & hydrograph, T = {T:g} years, "
                 f"AMC {dsg['amc']}, D = {dsg['D']:g} h", y=0.98, fontsize=12)
    fig.legend(handles=[Patch(color=RAIN, label="Total rainfall"),
                        Patch(color=LOSS, label="Losses"),
                        Line2D([0], [0], color=Q, lw=2.2, label="Discharge"),
                        Line2D([0], [0], marker="o", color=PEAK, lw=0, label="Qmax")],
               loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.02),
               frameon=True, edgecolor="black", fontsize=9)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.92, bottom=0.13)
    _save(fig, "Hyetograph_and_Hydrograph.png")

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.bar(tr, dsg["P"], width=dt * 0.9, color=RAIN, align="edge", label="Total P")
    ax.bar(tr, dsg["dPe"], width=dt * 0.9, color=PE, align="edge", label="Effective Pe")
    ax.set_xlabel("Time (h)")
    ax.set_ylabel("mm / interval")
    ax.set_title(f"Total & effective rainfall (SCS-CN, CN={dsg['CN']:.1f})")
    ax.legend(frameon=False)
    _clean(ax)
    _save(fig, "Rainfall_vs_EffectiveRainfall.png")

    fig, ax = plt.subplots(figsize=(9, 6))
    dd = _durations_ok(np.linspace(dt, 24, 200))
    for tv, col in zip(T_LIST, plt.cm.Blues(np.linspace(0.45, 0.95, len(T_LIST)))):
        ax.plot(dd, [point_depth(tv, d) for d in dd], color=col, lw=2.2, label=f"T={tv:g}")
    ax.set_xlabel("Duration D (h)")
    ax.set_ylabel("Rainfall depth (mm)")
    ax.set_title("Depth-duration-frequency curves (point depths)")
    ax.grid(True, color=GRID, lw=0.6)
    ax.legend(frameon=False)
    _clean(ax)
    _save(fig, "Rainfall_Depth_Duration_Curves.png")

    if idf_rows:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        dm = [r[0] for r in idf_rows]
        ax.plot(dm, [r[2] for r in idf_rows], "o-", color=RAIN, label="DDF x areal reduction factor")
        ax.plot(dm, [r[1] for r in idf_rows], "s--", color=LOSS, label="Maximum depth in hyetograph")
        ax.set_xscale("log")
        ax.set_xticks(dm)
        ax.set_xticklabels([str(d) for d in dm])
        ax.set_xlabel("Duration (min)")
        ax.set_ylabel("Depth (mm)")
        ax.set_title(f"Hyetograph consistency with the rainfall curve (T = {T:g})")
        ax.grid(True, color=GRID, lw=0.6)
        ax.legend(frameon=False)
        _clean(ax)
        _save(fig, "IDF_Consistency.png")

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.5))
    a1.plot(uh_t, uh_q, color=Q, lw=2)
    a1.set_xlabel("Time (h)")
    a1.set_ylabel("Q (m3/s)")
    a1.set_title(f"SCS unit hydrograph 1 cm, dt = {DT_MIN:g} min (T = {T:g})")
    a2.plot([a for a, _ in duh], [b for _, b in duh], color=Q, lw=2)
    a2.set_xlabel("t / Tp")
    a2.set_ylabel("Q / Qp")
    a2.set_title(f"SCS dimensionless unit hydrograph (PRF = {PRF:.0f})")
    for a in (a1, a2):
        a.grid(True, color=GRID, lw=0.6)
        _clean(a)
    fig.tight_layout()
    _save(fig, "Unit_Hydrograph.png")

    fig, ax = plt.subplots(figsize=(11, 5))
    styles = {"I": ":", "II": "-", "III": "--"}
    cols = dict(zip(T_LIST, plt.cm.viridis(np.linspace(0.1, 0.8, len(T_LIST)))))
    for s in scen:
        ax.plot(s["t"], s["Q"], styles.get(s["amc"], "-"), color=cols[s["T"]], lw=1.8,
                label=f"T={s['T']:g} AMC {s['amc']} ({s['Qmax']:.1f})")
    ax.set_xlabel("Time (h)")
    ax.set_ylabel("Q (m3/s)")
    ax.set_title("Scenario flood hydrographs (T x AMC)")
    ax.grid(True, color=GRID, lw=0.6)
    ax.legend(frameon=False, fontsize=8, ncol=3)
    _clean(ax)
    _save(fig, "Scenario_Hydrographs.png")

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.bar(tr, dsg["P"], width=dt * 0.9, color=RAIN, align="edge", zorder=2)
    ax.set_xlabel("Time (h)")
    ax.set_ylabel(f"Rainfall (mm / {DT_MIN:g} min)")
    ax.set_title(f"Design hyetograph ({dsg['hyeto']}), T = {T:g} years, "
                 f"D = {dsg['D']:g} h, P = {dsg['P'].sum():.1f} mm")
    ax.grid(axis="y", color=GRID, lw=0.6, zorder=0)
    _clean(ax)
    _save(fig, "Design_Hyetograph.png")

    d_min = _durations_ok(np.array([5, 10, 15, 30, 60, 120, 180, 360, 720, 1440], float) / 60.0) * 60.0
    if len(d_min):
        x_mm = np.array([idf_intensity(T, d / 60.0) for d in d_min])
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.plot(d_min, x_mm, "o-", color=RAIN, lw=2)
        for d, x in zip(d_min, x_mm):
            ax.annotate(f"{x:.1f}", xy=(d, x), xytext=(0, 7), textcoords="offset points",
                        ha="center", fontsize=7.5)
        ax.set_xscale("log")
        ax.set_xticks(d_min)
        ax.set_xticklabels([f"{int(round(d))}" for d in d_min])
        ax.set_xlabel("Duration (min, log scale)")
        ax.set_ylabel("Intensity (mm/h)")
        ax.set_title(f"Point intensity-duration curve, T = {T:g} years")
        ax.grid(True, which="both", color=GRID, lw=0.6)
        _clean(ax)
        _save(fig, f"IDF_Intensity_T{T:g}.png")

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(dsg["t"], dsg["Q"], color=Q, lw=2.2)
    ax.plot(dsg["tq"], dsg["Qmax"], "o", color=PEAK, ms=7)
    ax.annotate(f"Qmax = {dsg['Qmax']:.2f} m3/s\n(t = {dsg['tq']:.2f} h)",
                xy=(dsg["tq"], dsg["Qmax"]), xytext=(12, -28),
                textcoords="offset points", fontsize=9, color=PEAK)
    ax.set_xlabel("Time (h)")
    ax.set_ylabel("Discharge Q (m3/s)")
    ax.set_title(f"Outlet runoff hydrograph, T = {T:g} years, AMC {dsg['amc']}")
    ax.set_ylim(0, dsg["Qmax"] * 1.25)
    ax.grid(axis="y", color=GRID, lw=0.6)
    _clean(ax)
    _save(fig, "Runoff_Hydrograph.png")
    return saved


def run_scenarios(cn_ii, tc0, d_storm):
    duh = SCS_DUH_484
    scen, uh_by_t = [], {}
    for T in T_LIST:
        tc_t = tc_for_t(tc0, T)
        tl = (LAG_USER_MIN / 60.0 if TC_METHOD == "USER_LAG" and not TC_SCALE_T
              else TL_RATIO * tc_t)
        tp = tl + DT_HOURS / 2.0
        check_time_step(T, tc_t, tl, tp)
        qp, uh_t, uh, uh_err = scs_unit_hydrograph(A_KM2, tp, duh, DT_HOURS)
        uh_by_t[T] = dict(tc=tc_t, tl=tl, tp=tp, qp=qp, t=uh_t, u=uh, err=uh_err)

        depths, hyeto = make_hyetograph(T, d_storm, uh)
        for amc in AMC_LIST:
            cn = cn_for_amc(cn_ii, amc)
            s, ia = scs_cn_losses(cn)
            p_cum, pe_cum, d_pe = effective_rainfall(depths, ia, s)
            t_q, q = convolve(d_pe, uh, DT_HOURS)
            i = int(np.argmax(q))
            vol = trapz_integral(q, t_q * 3600.0)
            vol_th = pe_cum[-1] / 1000.0 * A_KM2 * 1e6
            scen.append(dict(T=T, amc=amc, CN=cn, S=s, Ia=ia, P=depths, dPe=d_pe,
                             Pcum=p_cum, Pecum=pe_cum, t=t_q, Q=q, Qmax=float(q[i]),
                             tq=float(t_q[i]), vol=vol, vol_th=vol_th, hyeto=hyeto,
                             D=d_storm, tc=tc_t, tl=tl, tp=tp, qp=qp))
    return scen, uh_by_t, duh


def _method_rows():
    rain = {"KOUTS": f"Koutsoyiannis IDF (alpha={ALPHA_IDF:g}, xi={XI_IDF:g})",
            "SHERMAN": "Sherman IDF i = a T^m/(d+c)^n "
                       f"(a={SHERMAN['a']}, m={SHERMAN['m']}, c={SHERMAN['c']}, "
                       f"n={SHERMAN['n']}, d in {SHERMAN['unit']})",
            "TABLE": f"DDF table {os.path.basename(DDF_FILE or '')}"}[RAIN_SOURCE]
    arf = {"NONE": "none", "GREEK": "Greece EGY (Koutsoyiannis & Xanthopoulos)",
           "US_LS": "USA Leclerc & Schaake (1972), TP-29 curves", "UK_FSR": "UK FSR/FEH (NERC 1975)",
           "CONST": f"constant {ARF_CONST:g}",
           "TABLE": f"table {os.path.basename(ARF_FILE or '')}"}[ARF_METHOD]
    dur = ("Greek rule: smallest of 6/12/24/48 h >= 3 tc" if DUR_RULE == "GREEK"
           else f"fixed {DUR_FIXED_H:g} h")
    pat = PATTERN_NAMES[PATTERN] + (f", peak {PEAK_POS * 100:.0f} %" if PATTERN == "ALT" else "")
    if WORST_PROFILE_FOR_T:
        pat += f"; worst profile for T >= {WORST_PROFILE_FOR_T:g}"
    rows = [("Preset", PRESET, "-"), ("Rainfall source", rain, "-"), ("Areal reduction", arf, "-"),
            ("tc method", TC_NAMES[TC_METHOD] + (", scaled with T" if TC_SCALE_T else ""), "-"),
            ("Storm duration rule", dur, "-"), ("Storm pattern", pat, "-")]
    if PATTERN in NRCS_TYPES and A_KM2:
        rows.append(("NRCS areal reduction",
                     f"ARF(24 h) = {areal_reduction_factor(A_KM2, 24.0):.4f} applied to the 24-h depth only", "-"))
    return rows


def main():
    global LAMBDA_STAR, BETA_STAR, ETA_STAR, _DDF, _ARF_TABLE, _USER_PATTERN
    _WARNED.clear()
    if DESIGN_T not in T_LIST or DESIGN_AMC not in AMC_LIST:
        raise RuntimeError("The design return period / AMC must be among the return periods / AMC values.")
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    dd = TOTAL_STREAM_LENGTH_KM / A_KM2 if TOTAL_STREAM_LENGTH_KM else None
    _msg(f"Watershed A = {A_KM2} km2" + (f", Dd = {dd:.3f} km/km2" if dd else ""))
    for name, val, unit in _method_rows():
        _msg(f"  {name}: {val}")

    idf_rows_gis, idf_src = [], "-"
    if RAIN_SOURCE == "KOUTS":
        idf_src = "manual"
        if IDF_FC is not None:
            LAMBDA_STAR, BETA_STAR, ETA_STAR, idf_rows_gis = idf_params_from_gis(IDF_FC, SUBBASIN)
            idf_src = f"GIS: {_src_name(IDF_FC)} ({len(idf_rows_gis)} polygons)"
            for r in idf_rows_gis:
                _msg(f"   share {r['fraction'] * 100:5.1f} %  lambda={r['lam']:.3f}  "
                     f"beta={r['beta']:.4f}  eta={r['eta']:.3f}")
        elif IDF_FC:
            _msg(f"WARNING: could not read the IDF polygons ({IDF_FC}) -- manual values are used.")
        _msg(f"IDF parameters ({idf_src}): lambda*={LAMBDA_STAR:.3f} beta*={BETA_STAR:.4f} "
             f"eta*={ETA_STAR:.3f} alpha={ALPHA_IDF:g} xi={XI_IDF:g}")
    elif RAIN_SOURCE == "TABLE":
        _DDF = load_ddf(DDF_FILE, DDF_UNITS, DDF_VALUES)
        idf_src = DDF_FILE
    if ARF_METHOD == "TABLE":
        _ARF_TABLE = sorted(read_two_columns(ARF_FILE, "ARF table"))
    if PATTERN == "USER":
        _USER_PATTERN = load_user_pattern(PATTERN_FILE)
    if ARF_METHOD == "NONE" and A_KM2 > 77.7:
        _msg("WARNING: no areal reduction on a watershed larger than 30 mi2 (77.7 km2); "
             "areal reduction is recommended for watersheds of this size.")
    if ARF_METHOD == "US_LS" and A_KM2 > 1036.0:
        _msg("WARNING: the Leclerc & Schaake (1972) ARF is fitted to the TP-29 curves, which "
             "cover areas up to 400 mi2 (1036 km2) [TP-29 Part 1 p.8].")
    if ARF_METHOD == "UK_FSR" and A_KM2 > 10000.0:
        _msg("WARNING: the FSR/FEH ARF is defined up to 10 000 km2.")

    if CN_II_MANUAL is not None:
        cn_ii, basin_km2, cover, burned = float(CN_II_MANUAL), None, None, 0.0
        _msg(f"\nCNII (manual) = {cn_ii:.2f}")
    else:
        if CNII_FC is None:
            raise RuntimeError("Without a CN layer, give CN_II_MANUAL.")
        cn_ii, basin_km2, cover, burned = compute_weighted_cn(CNII_FC, SUBBASIN, OUTPUT_FOLDER,
                                                              cn_field=CN_FIELD)
        _msg(f"\nArea-weighted CNII = {cn_ii:.2f}")
    for amc in ("I", "II", "III"):
        _msg(f"  CN{amc} = {cn_for_amc(cn_ii, amc):.2f}")

    tc0 = base_tc(cn_ii)
    d_storm = storm_duration(tc0)
    _msg(f"\ntc ({TC_NAMES[TC_METHOD]}) = {tc0:.3f} h ({tc0 * 60:.0f} min)"
         + (f", scaled with T from T = {TC_BASE_T:g}" if TC_SCALE_T else ""))
    _msg(f"Storm duration D = {d_storm:g} h, dt = {DT_MIN:g} min")
    if PATTERN in NRCS_TYPES:
        arf24 = areal_reduction_factor(A_KM2, 24.0)
        _msg(f"[Storm] {PATTERN_NAMES[PATTERN]}: ARF(24 h) = {arf24:.4f} applied to the 24-h depth "
             "only.")

    scen, uh_by_t, duh = run_scenarios(cn_ii, tc0, d_storm)

    _msg("\n T     tc(T)h  tL h   Tp h   Qp(1cm)  UH volume corr.")
    for T, u in uh_by_t.items():
        _msg(f"{T:5g}  {u['tc']:6.3f} {u['tl']:6.3f} {u['tp']:6.3f} {u['qp']:8.2f}   {u['err']:+.2f} %")

    _msg("\n T     AMC  CN     P(mm)   Pe(mm)  Qmax(m3/s)  t(h)  volume(10^3 m3)  dVol  hyetograph")
    for s in scen:
        dv = (s["vol"] - s["vol_th"]) / s["vol_th"] * 100 if s["vol_th"] > 0 else 0.0
        _msg(f"{s['T']:5g}  {s['amc']:<4} {s['CN']:5.1f} {s['P'].sum():7.1f} "
             f"{s['Pecum'][-1]:7.1f} {s['Qmax']:10.2f} {s['tq']:6.2f} "
             f"{s['vol'] / 1e3:12.1f}  {dv:+.2f} %  {s['hyeto']}")

    dsg = next(s for s in scen if s["T"] == DESIGN_T and s["amc"] == DESIGN_AMC)

    idf_rows = idf_consistency(dsg["P"], DESIGN_T, DT_HOURS, A_KM2)
    _msg(f"\nHyetograph vs areal rainfall curve (T={DESIGN_T:g}, {dsg['hyeto']}):")
    _msg(" d(min)  hyeto(mm)  DDF*ARF(mm)  diff")
    for d, h, hi, e in idf_rows:
        _msg(f"{d:6d} {h:11.1f} {hi:13.1f} {e:+8.1f} %")

    sed = stiny_sediment(dsg["Qmax"])
    if sed:
        _msg(f"\nStiny-Herheulidze: Pn={sed[0]:.0f} %, G={sed[1]:.2f} m3/s, Q+G={sed[2]:.2f} m3/s")

    O = OUTPUT_FOLDER
    save_csv(os.path.join(O, "Scenario_Summary.csv"),
             ["T_years", "AMC", "CN", "S_mm", "Ia_mm", "D_h", "Hyetograph", "tc_T_h", "tL_h",
              "Tp_h", "Qp_1cm_m3s", "P_mm", "Pe_mm", "Qmax_m3s", "t_Qmax_h", "Volume_m3"],
             [(s["T"], s["amc"], s["CN"], s["S"], s["Ia"], s["D"], s["hyeto"], s["tc"],
               s["tl"], s["tp"], s["qp"], float(s["P"].sum()), float(s["Pecum"][-1]),
               s["Qmax"], s["tq"], s["vol"]) for s in scen])
    n = max(len(s["Q"]) for s in scen)
    save_csv(os.path.join(O, "All_Scenarios_Hydrographs.csv"),
             ["Time_h"] + [f"Q_T{s['T']:g}_AMC{s['amc']}" for s in scen],
             [[i * DT_HOURS] + [float(s["Q"][i]) if i < len(s["Q"]) else 0.0 for s in scen]
              for i in range(n)])
    tr = np.arange(len(dsg["P"])) * DT_HOURS
    save_csv(os.path.join(O, "Rainfall_Effective_Rainfall.csv"),
             ["Time_h", "Rainfall_mm", "Cumulative_P_mm", "Cumulative_Pe_mm", "Effective_Pe_mm"],
             [tuple(map(float, r)) for r in zip(tr, dsg["P"], dsg["Pcum"], dsg["Pecum"], dsg["dPe"])])
    save_csv(os.path.join(O, "Composite_Hydrograph.csv"), ["Time_h", "Q_m3s"],
             [(float(a), float(b)) for a, b in zip(dsg["t"], dsg["Q"])])
    u = uh_by_t[DESIGN_T]
    save_csv(os.path.join(O, "SCS_Unit_Hydrograph_1cm.csv"), ["Time_h", "Q_m3s"],
             [(float(a), float(b)) for a, b in zip(u["t"], u["u"])])
    save_csv(os.path.join(O, "SCS_Dimensionless_UH.csv"), ["t_Tp", "Q_Qp"],
             [(float(a), float(b)) for a, b in duh])
    save_csv(os.path.join(O, "IDF_Consistency.csv"),
             ["Duration_min", "Hyetograph_max_mm", "DDF_areal_mm", "Diff_pct"], idf_rows)
    n_csv = 8
    if idf_rows_gis:
        save_csv(os.path.join(O, "IDF_Polygons.csv"),
                 ["Fraction", "Area_km2", "lambda", "beta", "eta"],
                 [(r["fraction"], r["area"], r["lam"], r["beta"], r["eta"]) for r in idf_rows_gis])
        n_csv += 1
    ddur = [5, 10, 15, 30, 60, 120, 180, 360, 720, 1440]
    rows = []
    for dm in ddur:
        r = [dm, areal_reduction_factor(A_KM2, dm / 60.0)]
        for tv in T_LIST:
            try:
                r.append(point_depth(tv, dm / 60.0))
            except RuntimeError:
                r.append(float("nan"))
        rows.append(r)
    save_csv(os.path.join(O, "Rainfall_Depths_and_ARF.csv"),
             ["Duration_min", "ARF"] + [f"Point_depth_T{tv:g}_mm" for tv in T_LIST], rows)
    n_csv += 1

    params = _method_rows() + [
        ("Area A", A_KM2, "km2"),
        ("Area from GIS", basin_km2 if basin_km2 else "-", "km2"),
        ("CN coverage", cover if cover else "-", "%"),
        ("Burned area", burned, "km2"),
        ("Perimeter", PERIMETER_KM, "km"),
        ("Hmin / Hmax / Hmean / Hout", f"{Z_MIN_M}/{Z_MAX_M}/{Z_MEAN_M}/{Z_OUT_M}", "m"),
        ("Drainage density Dd", dd if dd else "-", "km/km2"),
        ("Longest flow path L", L_KM if L_KM is not None else "-", "km"),
        ("Main channel slope", LM_PCT if LM_PCT is not None else "-", "%"),
        ("Mean watershed slope", MEAN_BASIN_SLOPE_PCT if MEAN_BASIN_SLOPE_PCT is not None else "-", "%"),
        ("CNII", cn_ii, "-"), ("CNI", cn_for_amc(cn_ii, "I"), "-"),
        ("CNIII", cn_for_amc(cn_ii, "III"), "-"),
        ("tc (base)", tc0, "h"),
        ("Storm duration D", d_storm, "h"),
        ("dt", DT_MIN, "min"),
        ("Hyetograph (design)", dsg["hyeto"], "-"),
        ("PRF", PRF, "-"),
        ("Design scenario", f"T={DESIGN_T:g}, AMC {DESIGN_AMC}", "-"),
        ("Design Qmax", dsg["Qmax"], "m3/s"),
        ("Time of Qmax", dsg["tq"], "h"),
    ]
    if RAIN_SOURCE == "KOUTS":
        params.insert(len(_method_rows()), ("IDF lambda* / beta* / eta* (source)",
                                            f"{LAMBDA_STAR}/{BETA_STAR}/{ETA_STAR} ({idf_src})", "-"))
    if sed:
        params += [("Stiny Pn", sed[0], "%"), ("Sediment discharge G", sed[1], "m3/s"),
                   ("Q + G", sed[2], "m3/s")]
    save_csv(os.path.join(O, "Hydrologic_Parameters.csv"), ["Parameter", "Value", "Units"], params)

    plots = make_plots(O, dsg, scen, u["t"], u["u"], duh, idf_rows) if MAKE_PLOTS else []
    _msg(f"\nOutputs in {O}: {n_csv} CSV + {len(plots)} PNG"
         + (" + CN_Subbasin.shp." if KEEP_INTERSECT_SHP and CN_II_MANUAL is None else "."))
    _msg("Computation completed.")
    return dict(scen=scen, dsg=dsg, sed=sed, tc0=tc0, D=d_storm)


def _msg(text=""):
    text = str(text)
    fb = _FEEDBACK
    if fb is None:
        print(text)
    elif text.strip().startswith("WARNING"):
        if hasattr(fb, "pushWarning"):
            fb.pushWarning(text.strip())
        else:
            fb.reportError(text.strip(), False)
    else:
        fb.pushInfo(text)


PRESET_GR = "Greece (FRMP / EGY / torrent regulation)"
PRESET_INT = "Custom (international)"

RAIN_OPTS = {"IDF formula: Koutsoyiannis / Greek EGY": "KOUTS",
             "IDF formula: Sherman  i = a·T^m / (d + c)^n": "SHERMAN",
             "Depth-duration-frequency table (CSV, e.g. NOAA Atlas 14)": "TABLE"}
ARF_OPTS = {"None": "NONE",
            "Greece: EGY (Koutsoyiannis & Xanthopoulos)": "GREEK",
            "USA: TP-29 curves (Leclerc & Schaake 1972)": "US_LS",
            "UK: FSR / FEH (NERC 1975)": "UK_FSR",
            "Constant factor": "CONST",
            "Table: duration (min) vs factor (CSV)": "TABLE"}
TC_OPTS = {"Giandotti": "GIANDOTTI", "Kirpich (1940)": "KIRPICH",
           "NRCS lag equation (NEH 630 Ch.15)": "NRCS_LAG",
           "Témez (Spain, 5.2-IC)": "TEMEZ",
           "User-specified tc": "USER_TC", "User-specified lag time": "USER_LAG"}
DUR_OPTS = {"Greek FRMP rule: smallest of 6/12/24/48 h ≥ 3·tc": "GREEK",
            "Fixed duration": "FIXED"}
PAT_OPTS = {"Alternating block": "ALT", "Worst profile (Greek FRMP)": "WORST",
            "NRCS 24-h Type I": "NRCS_I", "NRCS 24-h Type IA": "NRCS_IA",
            "NRCS 24-h Type II": "NRCS_II", "NRCS 24-h Type III": "NRCS_III",
            "User-defined cumulative pattern (CSV)": "USER"}
DDF_UNIT_OPTS = {"Auto (from file header)": "auto", "mm": "mm", "inches": "in"}
DDF_VAL_OPTS = {"Auto (from file header)": "auto", "Depth": "depth",
                "Intensity (per hour)": "intensity"}

GREEK_VALUES = dict(rain_src="IDF formula: Koutsoyiannis / Greek EGY", alpha_idf=0.18, xi_idf=0.18,
                    arf_method="Greece: EGY (Koutsoyiannis & Xanthopoulos)", tc_method="Giandotti",
                    tc_scale=True, dur_rule="Greek FRMP rule: smallest of 6/12/24/48 h ≥ 3·tc",
                    pattern="Alternating block", peak_pos="50", worst_t=1000.0,
                    design_t=100.0, dt_min=5.0, stiny=True)
INT_VALUES = dict(rain_src="Depth-duration-frequency table (CSV, e.g. NOAA Atlas 14)",
                  arf_method="None", tc_method="NRCS lag equation (NEH 630 Ch.15)",
                  tc_scale=False, dur_rule="Fixed duration", dur_fixed=24.0,
                  pattern="NRCS 24-h Type II", peak_pos="50", worst_t=None,
                  design_t=100.0, dt_min=5.0, stiny=False)

SH_UNITS = ["minutes", "hours"]
PEAK_OPTS = ["25", "33", "50", "67", "75"]
AMC_OPTS = ["I", "II", "III"]
M_OPTS = [1.30, 1.00, 0.80, 0.60]
GREEK_T_LIST = [50.0, 100.0, 1000.0]
INT_T_LIST = [10.0, 50.0, 100.0]


def _keys(d):
    return list(d.keys())


def _parse_t_list(text):
    out = []
    for tok in re.split(r"[;\s]+|,(?=\s)|,(?=\d)", str(text or "").strip()):
        if tok:
            try:
                out.append(float(tok))
            except ValueError:
                raise RuntimeError(f"Return periods: '{tok}' is not a number. Example: 50; 100; 1000")
    return sorted(set(out))


C_MOR, C_INFO = "Morphometry", "Additional morphometric data (information)"
C_RAIN, C_ARF = "1. Rainfall", "2. Areal reduction"
C_TC, C_STORM = "3. Time of concentration", "4. Design storm"
C_SCEN, C_BURN, C_ST, C_OUT = "Scenarios", "Burned areas", "Sediment discharge", "Outputs"


class SCSFloodHydrographInternationalQGIS(_ALG_BASE):

    def tr(self, text):
        return QCoreApplication.translate("SCSFloodHydrographInternational", text)

    def createInstance(self):
        return SCSFloodHydrographInternationalQGIS()

    def name(self):
        return "scs_flood_hydrograph_international"

    def displayName(self):
        return "Design Flood Hydrograph (SCS-CN, SCS UH 484) - International"

    def group(self):
        return "SCS Flood Hydrograph"

    def groupId(self):
        return "scs_flood_hydrograph"

    def shortHelpString(self):
        return ("Design flood hydrograph of a watershed with SCS-CN losses and the SCS unit "
                "hydrograph (PRF 484) (USDA-NRCS NEH 630). Rainfall (IDF formula or "
                "depth-duration-frequency table such as NOAA Atlas 14), areal reduction, time of "
                "concentration, storm duration and pattern (alternating block, worst profile, "
                "NRCS 24-h types, user pattern) are user options. Optional Stiny-Herheulidze "
                "sediment discharge.\n\n"
                "Settings preset:\n"
                "- Custom (international): the values of the form are used as entered "
                "(defaults: DDF table, no areal reduction, NRCS lag, fixed 24 h, NRCS Type II, "
                "T = 10; 50; 100).\n"
                "- Greece (FRMP / EGY / torrent regulation): the Greek FRMP / EGY settings "
                "replace the form values of sections 1-4, the return periods and the sediment "
                "option (EGY IDF with α = ξ = 0.18, EGY areal reduction, Giandotti with tc(T), "
                "smallest of 6/12/24/48 h ≥ 3·tc, alternating block 50 %, worst profile for "
                "T ≥ 1000, T = 50; 100; 1000, Δt = 5 min, Stiny-Herheulidze). To change any of "
                "these, choose Custom and set them in the form.\n\n"
                "To compute one sub-basin of a layer, select it and tick 'Selected features "
                "only'. Fields left empty are detected by name (CN, λ, β, η).\n\n"
                "Outputs in the output folder: CSV tables (separator ';', decimal comma), PNG "
                "charts and CN_Subbasin.shp.")

    def flags(self):
        return super().flags() | QgsProcessingAlgorithm.FlagNoThreading

    def _add(self, p, category=None, advanced=False):
        if category:
            p.setDescription(f"[{category}] {p.description()}")
        if advanced:
            p.setFlags(p.flags() | QgsProcessingParameterDefinition.FlagAdvanced)
        self.addParameter(p)

    def initAlgorithm(self, config=None):
        P = QgsProcessing
        poly = [P.TypeVectorPolygon]
        D = QgsProcessingParameterNumber.Double
        Num = QgsProcessingParameterField.Numeric
        Any = QgsProcessingParameterField.Any

        def num(name, label, cat=None, default=None, lo=None, hi=None, optional=True, adv=False):
            p = QgsProcessingParameterNumber(name, label, D, default, optional)
            if lo is not None:
                p.setMinimum(lo)
            if hi is not None:
                p.setMaximum(hi)
            self._add(p, cat, adv)

        def enum(name, label, options, default, cat=None, optional=False):
            self._add(QgsProcessingParameterEnum(name, label, [str(o) for o in options],
                                                 False, default, optional), cat)

        def field(name, label, parent, ftype, default, cat=None):
            self._add(QgsProcessingParameterField(name, label, default, parent, ftype,
                                                  False, True), cat)

        def ffile(name, label, cat):
            self._add(QgsProcessingParameterFile(name, label, QgsProcessingParameterFile.File,
                                                 "", None, True,
                                                 "CSV / TXT (*.csv *.txt);;All files (*.*)"), cat)

        enum("preset", "Settings preset", [PRESET_INT, PRESET_GR], 0)
        self._add(QgsProcessingParameterFeatureSource("basin", "Watershed", poly))
        self._add(QgsProcessingParameterFeatureSource("cn_fc", "Curve Number polygons", poly))
        field("cn_field", "Curve Number field (empty = field named CN)", "cn_fc", Any, "CN")

        num("area", "Area A (km²) (empty = from the watershed polygon)", C_MOR, lo=0.000001)
        num("l_km", "Longest flow path / main channel length L (km)", C_MOR)
        num("z_mean", "Mean basin elevation Hmean (m)", C_MOR)
        num("z_out", "Outlet elevation Hout (m)", C_MOR)
        num("lm_pct", "Main channel slope (%)", C_MOR)
        num("slope", "Mean watershed slope (%)", C_MOR)
        num("z_min", "Minimum elevation Hmin (m)", C_INFO, adv=True)
        num("z_max", "Maximum elevation Hmax (m)", C_INFO, adv=True)
        num("perim", "Perimeter (km)", C_INFO, adv=True)
        num("stream_len", "Total stream network length (km)", C_INFO, adv=True)

        enum("rain_src", "Rainfall source", _keys(RAIN_OPTS), 2, C_RAIN)
        self._add(QgsProcessingParameterFeatureSource(
            "idf_fc", "IDF parameter polygons (Koutsoyiannis form)", poly, None, True), C_RAIN)
        field("lam_field", "λ field (empty = field named λ)", "idf_fc", Num, None, C_RAIN)
        field("beta_field", "β field (empty = field named β)", "idf_fc", Num, None, C_RAIN)
        field("eta_field", "η field (empty = field named η)", "idf_fc", Num, None, C_RAIN)
        num("lam_man", "λ* (without IDF polygons)", C_RAIN)
        num("beta_man", "β* (without IDF polygons)", C_RAIN)
        num("eta_man", "η* (without IDF polygons)", C_RAIN)
        num("alpha_idf", "α (h)", C_RAIN, 0.18)
        num("xi_idf", "ξ", C_RAIN, 0.18)
        num("sh_a", "Sherman a (i in mm/h)", C_RAIN)
        num("sh_m", "Sherman m (exponent of T)", C_RAIN)
        num("sh_c", "Sherman c", C_RAIN)
        num("sh_n", "Sherman n", C_RAIN)
        enum("sh_unit", "Sherman duration unit", SH_UNITS, 0, C_RAIN)
        ffile("ddf_file", "Depth-duration-frequency table (CSV / TXT)", C_RAIN)
        enum("ddf_units", "Table units", _keys(DDF_UNIT_OPTS), 0, C_RAIN)
        enum("ddf_values", "Table values", _keys(DDF_VAL_OPTS), 0, C_RAIN)

        enum("arf_method", "Areal reduction method", _keys(ARF_OPTS), 0, C_ARF)
        num("arf_const", "Constant areal reduction factor", C_ARF, 1.0, 0.25, 1.0)
        ffile("arf_file", "ARF table (duration min; factor)", C_ARF)

        enum("tc_method", "Time of concentration method", _keys(TC_OPTS), 2, C_TC)
        num("tc_user", "User tc (h)", C_TC)
        num("lag_user", "User lag time tL (min)", C_TC)
        self._add(QgsProcessingParameterBoolean(
            "tc_scale", "Scale tc with return period (Greek FRMP, tc(T) = tc·√(i5/iT))", False), C_TC)

        enum("dur_rule", "Storm duration rule", _keys(DUR_OPTS), 1, C_STORM)
        num("dur_fixed", "Fixed storm duration (h)", C_STORM, 24.0, 0.000001)
        enum("pattern", "Storm pattern", _keys(PAT_OPTS), 4, C_STORM)
        enum("peak_pos", "Alternating block peak position (%)", PEAK_OPTS, 2, C_STORM)
        ffile("pattern_file", "User pattern (CSV: time fraction; cumulative depth fraction)", C_STORM)
        num("worst_t", "Use worst profile for T ≥ (years), empty = never", C_STORM)

        self._add(QgsProcessingParameterString("t_list", "Return periods T (years), e.g. 10; 50; 100",
                                               "10; 50; 100"), C_SCEN)
        num("design_t", "Design return period (years)", C_SCEN, 100.0, optional=False)
        enum("design_amc", "Design antecedent moisture condition (AMC)", AMC_OPTS, 1, C_SCEN)
        num("dt_min", "Time step Δt (min)", C_SCEN, 5.0, 1.0, 60.0, optional=False)

        self._add(QgsProcessingParameterFeatureSource("burn_fc", "Burned area polygons", poly,
                                                      None, True), C_BURN)
        field("burn_field", "ΔCN field (empty = uniform ΔCN)", "burn_fc", Num, None, C_BURN)
        num("burn_dcn", "Uniform ΔCN", C_BURN, 10.0, 0.0, 30.0)

        self._add(QgsProcessingParameterBoolean(
            "stiny", "Compute Stiny-Herheulidze sediment discharge", False), C_ST)
        num("pn", "Pn (%) (empty = from the mean watershed slope)", C_ST)
        enum("m", "Torrentiality coefficient m", [f"{x:.2f}" for x in M_OPTS], 1, C_ST)
        num("gamma_n", "Sediment specific weight γn (t/m³)", C_ST, 2.6, 1.5, 2.6)

        self._add(QgsProcessingParameterFolderDestination("out_folder", "Output folder"))
        self._add(QgsProcessingParameterBoolean(
            "keep_shp", "Save CN x watershed intersection (CN_Subbasin.shp)", True), C_OUT)
        self._add(QgsProcessingParameterBoolean("plots", "Create PNG charts", True), C_OUT)

        self.addOutput(QgsProcessingOutputNumber("qmax_out", "Design peak discharge Qmax (m³/s)"))
        self.addOutput(QgsProcessingOutputNumber("qg_out", "Water and sediment discharge Q + G (m³/s)"))

    def _num(self, parameters, name, context):
        if name not in parameters:
            return self.parameterDefinition(name).defaultValue()
        raw = parameters.get(name)
        if _val(raw) is None or (isinstance(raw, str) and not raw.strip()):
            return None
        return self.parameterAsDouble(parameters, name, context)

    def _field(self, parameters, name, context):
        get = getattr(self, "parameterAsStrings", None) or self.parameterAsFields
        f = get(parameters, name, context)
        return str(f[0]) if f and _val(f[0]) else None

    def _read(self, parameters, context):
        n = lambda k: self._num(parameters, k, context)
        e = lambda k: self.parameterAsEnum(parameters, k, context)
        s = lambda k: self.parameterAsSource(parameters, k, context)
        fl = lambda k: self.parameterAsFile(parameters, k, context) or None
        b = lambda k: self.parameterAsBoolean(parameters, k, context)
        v = dict(
            preset=[PRESET_INT, PRESET_GR][e("preset")],
            basin=s("basin"), cn_fc=s("cn_fc"), cn_field=self._field(parameters, "cn_field", context),
            area=n("area"), l_km=n("l_km"), z_mean=n("z_mean"), z_out=n("z_out"),
            lm_pct=n("lm_pct"), slope=n("slope"), z_min=n("z_min"), z_max=n("z_max"),
            perim=n("perim"), stream_len=n("stream_len"),
            rain_src=_keys(RAIN_OPTS)[e("rain_src")], idf_fc=s("idf_fc"),
            lam_field=self._field(parameters, "lam_field", context),
            beta_field=self._field(parameters, "beta_field", context),
            eta_field=self._field(parameters, "eta_field", context),
            lam_man=n("lam_man"), beta_man=n("beta_man"), eta_man=n("eta_man"),
            alpha_idf=n("alpha_idf"), xi_idf=n("xi_idf"),
            sh_a=n("sh_a"), sh_m=n("sh_m"), sh_c=n("sh_c"), sh_n=n("sh_n"),
            sh_unit=SH_UNITS[e("sh_unit")], ddf_file=fl("ddf_file"),
            ddf_units=_keys(DDF_UNIT_OPTS)[e("ddf_units")],
            ddf_values=_keys(DDF_VAL_OPTS)[e("ddf_values")],
            arf_method=_keys(ARF_OPTS)[e("arf_method")], arf_const=n("arf_const"),
            arf_file=fl("arf_file"),
            tc_method=_keys(TC_OPTS)[e("tc_method")], tc_user=n("tc_user"), lag_user=n("lag_user"),
            tc_scale=b("tc_scale"),
            dur_rule=_keys(DUR_OPTS)[e("dur_rule")], dur_fixed=n("dur_fixed"),
            pattern=_keys(PAT_OPTS)[e("pattern")], peak_pos=PEAK_OPTS[e("peak_pos")],
            pattern_file=fl("pattern_file"), worst_t=n("worst_t"),
            t_list=_parse_t_list(self.parameterAsString(parameters, "t_list", context)),
            design_t=n("design_t"), design_amc=AMC_OPTS[e("design_amc")], dt_min=n("dt_min"),
            burn_fc=s("burn_fc"), burn_field=self._field(parameters, "burn_field", context),
            burn_dcn=n("burn_dcn"),
            stiny=b("stiny"), pn=n("pn"), m=M_OPTS[e("m")], gamma_n=n("gamma_n"),
            keep_shp=b("keep_shp"), plots=b("plots"),
        )
        overridden = []
        if v["preset"] == PRESET_GR:
            for k, val in GREEK_VALUES.items():
                if v[k] != val:
                    overridden.append(k)
                v[k] = val
            if v["t_list"] != GREEK_T_LIST:
                overridden.append("t_list")
            v["t_list"] = list(GREEK_T_LIST)
        if v["cn_fc"] is not None and not v["cn_field"]:
            for want in ("CN", "c"):
                if _find_field(v["cn_fc"], want) is not None:
                    v["cn_field"] = _find_field(v["cn_fc"], want).name()
                    break
        if v["idf_fc"] is not None:
            for k, want in (("lam_field", "λ"), ("beta_field", "β"), ("eta_field", "η")):
                if not v[k] and _find_field(v["idf_fc"], want) is not None:
                    v[k] = _find_field(v["idf_fc"], want).name()
        return v, overridden

    def _errors(self, v):
        errs = []

        def need(keys, text):
            if any(v[k] is None for k in keys):
                errs.append(text)

        if not v["cn_field"]:
            errs.append("Select the Curve Number field (no field named CN was found).")
        elif v["cn_fc"] is not None and _find_field(v["cn_fc"], v["cn_field"]) is None:
            errs.append(f"Field '{v['cn_field']}' does not exist in the Curve Number layer.")
        rain = RAIN_OPTS[v["rain_src"]]
        if rain == "KOUTS":
            if v["idf_fc"] is not None:
                for k, sym in (("lam_field", "λ"), ("beta_field", "β"), ("eta_field", "η")):
                    if not v[k]:
                        errs.append(f"Select the {sym} field from the IDF parameter polygons.")
            else:
                need(("lam_man", "beta_man", "eta_man"), "Without IDF polygons, enter λ*, β* and η*.")
            need(("alpha_idf", "xi_idf"), "Enter α and ξ (Greece: 0.18).")
        elif rain == "SHERMAN":
            need(("sh_a", "sh_m", "sh_c", "sh_n"), "Enter the Sherman IDF coefficients.")
        elif rain == "TABLE":
            if not v["ddf_file"]:
                errs.append("Select the depth-duration-frequency table.")

        arf = ARF_OPTS[v["arf_method"]]
        if arf == "CONST":
            need(("arf_const",), "Enter the areal reduction factor.")
        elif arf == "TABLE" and not v["arf_file"]:
            errs.append("Select the ARF table.")

        tc = TC_OPTS[v["tc_method"]]
        if tc == "GIANDOTTI":
            need(("l_km", "z_mean", "z_out"), "Giandotti needs L, Hmean and Hout.")
            if v["z_mean"] is not None and v["z_out"] is not None and v["z_mean"] <= v["z_out"]:
                errs.append("Outlet elevation must be lower than mean basin elevation.")
        elif tc in ("KIRPICH", "TEMEZ"):
            need(("l_km", "lm_pct"), "This method needs L and the main channel slope.")
        elif tc == "NRCS_LAG":
            need(("l_km", "slope"), "The NRCS lag equation needs L and the mean watershed slope.")
        elif tc == "USER_TC":
            need(("tc_user",), "Enter tc in hours.")
        elif tc == "USER_LAG":
            need(("lag_user",), "Enter the lag time in minutes.")
        for k, label in (("lm_pct", "Main channel slope"), ("slope", "Mean watershed slope"),
                         ("l_km", "L"), ("tc_user", "User tc"), ("lag_user", "User lag time")):
            if v[k] is not None and v[k] <= 0:
                errs.append(f"{label} must be greater than 0.")

        pat = PAT_OPTS[v["pattern"]]
        if pat == "USER" and not v["pattern_file"]:
            errs.append("Select the storm pattern file.")
        if not pat.startswith("NRCS") and DUR_OPTS[v["dur_rule"]] == "FIXED":
            need(("dur_fixed",), "Enter the storm duration.")

        if not v["t_list"]:
            errs.append("Enter at least one return period.")
        elif v["design_t"] is not None and v["design_t"] not in v["t_list"]:
            errs.append("Design return period must be one of the return periods.")
        if v["stiny"] and v["slope"] is None and v["pn"] is None:
            errs.append("Enter Pn or the mean watershed slope (Morphometry).")
        if v["pn"] is not None and not (0 < v["pn"] < 100):
            errs.append("Pn must be between 0 and 100 %.")
        return errs

    def checkParameterValues(self, parameters, context):
        ok, msg = super().checkParameterValues(parameters, context)
        if not ok:
            return ok, msg
        try:
            v, _o = self._read(parameters, context)
        except Exception as ex:
            return False, str(ex)
        errs = self._errors(v)
        if errs:
            return False, "\n".join(errs)
        return True, ""

    def processAlgorithm(self, parameters, context, feedback):
        global _FEEDBACK, _CONTEXT
        v, overridden = self._read(parameters, context)
        errs = self._errors(v)
        if errs:
            raise QgsProcessingException("\n".join(errs))
        out = self.parameterAsFileOutput(parameters, "out_folder", context)
        f = lambda k, default=None: float(v[k]) if v[k] is not None else default
        g = globals()
        g.update(
            PRESET=v["preset"],
            SUBBASIN=v["basin"], CNII_FC=v["cn_fc"], CN_FIELD=v["cn_field"],
            SUBBASIN_WHERE=None, CN_II_MANUAL=None,
            OUTPUT_FOLDER=out,
            KEEP_INTERSECT_SHP=bool(v["keep_shp"]), MAKE_PLOTS=bool(v["plots"]),
            BURN_FC=v["burn_fc"],
            BURN_DCN_FIELD=v["burn_field"] if v["burn_fc"] is not None and v["burn_field"] else None,
            BURN_DCN=f("burn_dcn", 10.0),
            L_KM=f("l_km"), Z_MEAN_M=f("z_mean"), Z_OUT_M=f("z_out"),
            LM_PCT=f("lm_pct"), MEAN_BASIN_SLOPE_PCT=f("slope"),
            Z_MIN_M=v["z_min"] if v["z_min"] is not None else "-",
            Z_MAX_M=v["z_max"] if v["z_max"] is not None else "-",
            PERIMETER_KM=v["perim"] if v["perim"] is not None else "-",
            TOTAL_STREAM_LENGTH_KM=v["stream_len"],
            RAIN_SOURCE=RAIN_OPTS[v["rain_src"]],
            ALPHA_IDF=f("alpha_idf", 0.18), XI_IDF=f("xi_idf", 0.18),
            SHERMAN=dict(a=f("sh_a"), m=f("sh_m"), c=f("sh_c"), n=f("sh_n"),
                         unit=v["sh_unit"] or "minutes"),
            DDF_FILE=v["ddf_file"], DDF_UNITS=DDF_UNIT_OPTS.get(v["ddf_units"], "auto"),
            DDF_VALUES=DDF_VAL_OPTS.get(v["ddf_values"], "auto"),
            ARF_METHOD=ARF_OPTS[v["arf_method"]], ARF_CONST=f("arf_const", 1.0), ARF_FILE=v["arf_file"],
            TC_METHOD=TC_OPTS[v["tc_method"]], TC_USER_H=f("tc_user"), LAG_USER_MIN=f("lag_user"),
            TC_SCALE_T=bool(v["tc_scale"]),
            DUR_RULE=DUR_OPTS[v["dur_rule"]], DUR_FIXED_H=f("dur_fixed", 24.0),
            PATTERN=PAT_OPTS[v["pattern"]], PEAK_POS=float(v["peak_pos"] or 50) / 100.0,
            PATTERN_FILE=v["pattern_file"], WORST_PROFILE_FOR_T=f("worst_t"),
            T_LIST=sorted(float(x) for x in v["t_list"]),
            DESIGN_T=float(v["design_t"]), DESIGN_AMC=str(v["design_amc"]),
            DT_MIN=float(v["dt_min"]), DT_HOURS=float(v["dt_min"]) / 60.0,
            STINY=(dict(pn_pct=v["pn"], m=f("m", 1.0), gamma_n=f("gamma_n", 2.6))
                   if v["stiny"] else None),
            IDF_FC=None,
        )
        if g["PEAK_POS"] in (0.33, 0.67):
            g["PEAK_POS"] = round(g["PEAK_POS"] * 3) / 3.0
        _FEEDBACK, _CONTEXT = feedback, context
        try:
            if overridden:
                _msg(f"Preset '{PRESET_GR}': the Greek settings replaced the form values of "
                     f"{', '.join(overridden)}.")
            if g["RAIN_SOURCE"] == "KOUTS":
                if v["idf_fc"] is not None:
                    g["IDF_FC"] = v["idf_fc"]
                    g["IDF_FIELDS"] = dict(lam=v["lam_field"], beta=v["beta_field"],
                                           eta=v["eta_field"], alpha="α", xi="ξ")
                else:
                    g["LAMBDA_STAR"] = float(v["lam_man"])
                    g["BETA_STAR"] = float(v["beta_man"])
                    g["ETA_STAR"] = float(v["eta_man"])
            if v["area"] is not None:
                g["A_KM2"] = float(v["area"])
            else:
                g["A_KM2"] = round(_geodesic_km2(v["basin"]), 3)
                _msg(f"Area A from GIS = {A_KM2:.3f} km2")
            res = main()
        except RuntimeError as ex:
            raise QgsProcessingException(str(ex))
        finally:
            _FEEDBACK, _CONTEXT = None, None
        return {"out_folder": out, "qmax_out": float(res["dsg"]["Qmax"]),
                "qg_out": float(res["sed"][2]) if res["sed"] else None}
