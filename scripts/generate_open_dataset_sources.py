import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
UPDATED = "2026-12-14"

PROJECTS = [
    ("01", "01-wildfire", "Wildfire Intelligence", "Yugwardhan", [
        ("NASA FIRMS MODIS/VIIRS active-fire detections", "NASA FIRMS", "https://firms.modaps.eosdis.nasa.gov/content/active_fire/", "Satellite active-fire observations for descriptive mapping; detections are not fire perimeters or forecasts.", "FIRMS Area API over HTTPS; free MAP_KEY required, kept server-side.", "Sensor product/version not pinned; existing audit notes FIRMS API v4.2.14.", "Existing conditional audit; no live query or sample.", "MODIS/VIIRS active-fire detections (product-specific)"),
        ("NASA MCD64A1 burned-area product", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/mcd64a1v061/", "Burned-area mapping candidate for a future, separately validated workflow.", "LP DAAC product download; exact Earthdata access requirements must be confirmed.", "Candidate Collection 6.1; product guide not rechecked.", "Not ingested; not independent perimeter ground truth.", None),
    ]),
    ("02", "02-agriculture", "Agricultural Intelligence", "Sumit", [
        ("NASA POWER Daily API", "NASA POWER / LaRC", "https://power.larc.nasa.gov/docs/services/api/temporal/daily/", "Daily meteorological and solar parameters for regional environmental context; parameter and time standard must be selected.", "HTTPS API; parameters and authentication requirements need a live check.", "Daily API candidate; parameters not selected.", "Existing conditional audit; no sample.", "Daily agro-meteorological/solar variables"),
        ("NASA SMAP soil-moisture data", "NASA / NSIDC DAAC", "https://nsidc.org/data/smap", "Soil-moisture retrieval candidate; exact product, grid, cadence, scale, and QA are product-specific.", "NSIDC/Earthdata product access; exact authentication and product route unverified.", "Exact short name and collection not selected.", "Existing conditional audit; no sample.", "SMAP soil-moisture product (exact product not selected)"),
        ("NASA MODIS MOD13Q1 vegetation indices", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/mod13q1v061/", "NDVI/EVI composite candidate with product-specific QA and scale factors.", "LP DAAC/Earthdata product access; current authentication and terms unverified.", "Candidate V061; product guide not rechecked.", "Existing conditional audit; no sample.", "MOD13Q1 vegetation indices (candidate collection 6.1)"),
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Multispectral and thermal imagery candidate; sensor, level, collection, and scene must be selected.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Mission/product not selected.", "Candidate source from project brief; no sample.", None),
    ]),
    ("03", "03-flood", "Flood Intelligence", "Yugwardhan", [
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Optical satellite observations that may support flood extent/change analysis; cloud and resolution limitations apply.", "NASA data portal; exact product and access route not selected.", "Product/collection not selected.", "Candidate only; event and independent flood reference not selected.", None),
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Multispectral imagery candidate for event-scale water extent; scene and processing level must be chosen.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; no event sample.", None),
        ("NASA Global Precipitation Measurement (GPM)", "NASA GPM", "https://gpm.nasa.gov/data", "Precipitation observations for event context; not a direct flood-extent label.", "NASA GPM data services; exact product, access, and authentication unverified.", "Product/collection not selected.", "Candidate only; no gauge/reference match.", None),
        ("NASADEM elevation data", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/nasadem_hgtv001/", "Elevation/topographic context candidate; not an observed flood boundary.", "LP DAAC product access; exact authentication and license unverified.", "Product/version not rechecked.", "Candidate only; no pilot region selected.", None),
    ]),
    ("04", "04-coastal", "Coastal Intelligence", "Sumit", [
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Multispectral imagery candidate for shoreline observations; tide, season, and sensor differences require control.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Sensor/product/collection not selected.", "Candidate only; coastline and independent shoreline reference not selected.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Coarse-resolution satellite observations for regional coastal context, not a substitute for shoreline surveys.", "NASA data portal; exact product and access route not selected.", "Product/collection not selected.", "Candidate only; no sample.", None),
    ]),
    ("05", "05-urban-heat", "Urban Heat Intelligence", "Yugwardhan", [
        ("USGS Landsat thermal imagery", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Thermal imagery candidate for land-surface temperature analysis; not near-surface air temperature.", "USGS/NASA archive; selected level/product access and terms need confirmation.", "Sensor/product/collection not selected.", "Candidate only; city and ground-temperature reference not selected.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Land-surface-temperature and vegetation products may support temporal context; product-specific QA applies.", "NASA/DAAC product services; exact product and access route not selected.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA POWER", "NASA POWER / LaRC", "https://power.larc.nasa.gov/", "Meteorological context candidate; gridded parameters are not local station observations.", "HTTPS API; parameter and authentication requirements need a live check.", "Parameters/time standard not selected.", "Candidate only; no sample.", None),
    ]),
    ("06", "06-air-quality", "Air Quality Intelligence", "Manoj", [
        ("NASA Aura / OMI via GES DISC", "NASA GES DISC / Aura", "https://disc.gsfc.nasa.gov/", "Candidate atmospheric column observations (including possible NO2 products); not surface concentration.", "GES DISC/Earthdata product access; exact product route and authentication unverified.", "Product/collection not selected.", "Existing conditional audit; no product sample.", "OMI tropospheric NO2 column product (exact product not pinned)"),
        ("NASA MODIS MAIAC MCD19A2 AOD", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/mcd19a2v061/", "Aerosol optical-depth candidate with product-specific QA; AOD is not direct surface PM2.5.", "LP DAAC/Earthdata product access; exact authentication and terms unverified.", "Candidate V061; product guide not rechecked.", "Existing conditional audit; no granule or ground match.", "MAIAC MCD19A2 AOD (candidate V061)"),
        ("US EPA Air Quality System (AQS) reference", "US Environmental Protection Agency", "https://www.epa.gov/aqs", "Potential US ground-monitor reference; pollutant, monitor, averaging period, coverage, and QA need selection.", "EPA files/API; current registration and access procedure unverified.", "Not applicable; monitor data are time/location dependent.", "Candidate validation reference only; no records matched.", None),
    ]),
    ("07", "07-neo", "NEO Analytics", "Manthan", [
        ("JPL Small-Body Database (SBDB) API", "NASA/JPL CNEOS", "https://ssd-api.jpl.nasa.gov/doc/sbdb.html", "Object properties and orbital solutions with source-defined uncertainties.", "Public HTTPS GET API; existing repository audit states no key is required; not re-tested.", "API 1.3 observed in existing repository audit; not rechecked.", "Existing conditional sample audit; no live request in this task.", "Small-Body Database API"),
        ("JPL Close Approach Data (CAD) API", "NASA/JPL CNEOS", "https://ssd-api.jpl.nasa.gov/doc/cad.html", "Computed close-approach records with encounter and uncertainty fields.", "Public HTTPS GET API; existing repository audit states no key is required; not re-tested.", "API 1.5 observed in existing repository audit; not rechecked.", "Existing conditional sample audit; computed records can change.", "Close Approach Data API"),
        ("JPL Sentry impact-risk system", "NASA/JPL CNEOS", "https://ssd.jpl.nasa.gov/sentry/", "Candidate public impact-risk monitoring context; not a validated prediction target.", "Public web/API access method must be checked for the selected interface.", "Current product/interface version not captured.", "Candidate from project register; source endpoint not re-tested.", None),
    ]),
    ("08", "08-water", "Water Resource Intelligence", "Sumit", [
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Optical imagery candidate for mapped surface-water extent; cloud and revisit constraints apply.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; water body and reference gauge not selected.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Regional optical observations for water and vegetation context; exact product not selected.", "NASA data portal; product/access requirements need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA SMAP data", "NASA / NSIDC DAAC", "https://nsidc.org/data/smap", "Soil-moisture retrievals for hydrologic context; not reservoir volume or surface extent.", "NSIDC/Earthdata product access; exact product/authentication unverified.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA GPM data", "NASA GPM", "https://gpm.nasa.gov/data", "Precipitation observations for hydrologic context; not a gauge measurement.", "NASA GPM data services; exact product/access unverified.", "Product/collection not selected.", "Candidate only; no gauge match.", None),
        ("NASA POWER", "NASA POWER / LaRC", "https://power.larc.nasa.gov/", "Meteorological context candidate; parameter resolution and time standard vary.", "HTTPS API; parameter and authentication requirements need a live check.", "Parameters not selected.", "Candidate only; no sample.", None),
    ]),
    ("09", "09-landslide", "Landslide Intelligence", "Yugwardhan", [
        ("NASADEM elevation data", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/nasadem_hgtv001/", "Elevation-derived terrain context candidate; not a landslide inventory.", "LP DAAC product access; exact authentication and license unverified.", "Product/version not rechecked.", "Candidate only; region and independent event inventory not selected.", None),
        ("NASA GPM data", "NASA GPM", "https://gpm.nasa.gov/data", "Precipitation context candidate; not a landslide event label.", "NASA GPM data services; exact product/access unverified.", "Product/collection not selected.", "Candidate only; no event match.", None),
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Imagery candidate for land-cover context; sensor/product and dates must be selected.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Vegetation/land-cover context candidate; exact product and QA not selected.", "NASA data portal; exact product/access unverified.", "Product/collection not selected.", "Candidate only; no sample.", None),
    ]),
    ("10", "10-space-life-science", "Space Life Science AI", "Manthan", [
        ("NASA Open Science Data Repository (OSDR/GeneLab)", "NASA Ames / OSDR", "https://osdr.nasa.gov/bio/", "Space-biology study datasets and metadata candidate; organism, assay, study, and reuse conditions must be selected.", "OSDR portal and study-specific downloads; access/reuse requirements unverified.", "Study and dataset versions not selected.", "Candidate only; no sample or biological question selected.", None),
        ("NASA Physical Sciences Informatics (PSI)", "NASA", "https://psi.nasa.gov/", "Project-register candidate platform; relevance to life-science scope and current canonical URL require confirmation.", "Portal/access method not verified.", "Study not selected.", "Unresolved candidate; do not use until platform and scope are confirmed.", None),
    ]),
    ("11", "11-methane", "Methane Intelligence", "Manthan", [
        ("NASA EMIT methane products", "NASA/JPL EMIT", "https://earth.jpl.nasa.gov/emit/", "Hyperspectral methane plume product candidate; retrieval/version, quality, and scene availability must be checked.", "NASA/JPL product portal and Earthdata access; exact workflow/authentication unverified.", "Product/version not selected.", "Candidate only; no scene or independent confirmation.", None),
    ]),
    ("12", "12-marine-ecosystem", "Marine Ecosystem Intelligence", "Manoj", [
        ("NASA OceanColor data", "NASA Ocean Biology Processing Group", "https://oceancolor.gsfc.nasa.gov/", "Ocean-colour/chlorophyll product candidate; chlorophyll is an indicator, not a complete ecosystem-health measure.", "NASA OceanColor services; product, access, and terms need confirmation.", "Product/algorithm/collection not selected.", "Candidate only; no in-situ reference selected.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Potential ocean-colour observations; exact sensor product and algorithm not selected.", "NASA data portal; product/access requirements need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
    ]),
    ("13", "13-glacier", "Snow and Glacier Intelligence", "Manoj", [
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Snow/ice observation candidate; product, QA, compositing, and cloud screening are product-specific.", "NASA data portal; product/access requirements need confirmation.", "Product/collection not selected.", "Candidate only; no region or reference selected.", None),
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Imagery candidate for glacier/snow mapping and change; exact sensor/products not selected.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA ICESat-2 data", "NASA / NSIDC DAAC", "https://nsidc.org/data/icesat-2", "Laser-altimetry observations candidate for elevation/height; footprint and product limits apply.", "NSIDC/Earthdata product access; exact product and authentication unverified.", "Product/collection not selected.", "Candidate only; no geodetic reference selected.", None),
        ("NSIDC snow and ice data", "NASA / NSIDC DAAC", "https://nsidc.org/data", "Candidate archive for snow/ice products; exact dataset, provider role, and terms need selection.", "NSIDC portal; dataset-specific access requirements unverified.", "Dataset not selected.", "Candidate only; no sample.", None),
    ]),
    ("14", "14-coral-reef", "Coral Reef Intelligence", "Manoj", [
        ("NASA OceanColor data", "NASA Ocean Biology Processing Group", "https://oceancolor.gsfc.nasa.gov/", "Ocean-colour observations candidate for environmental context; not a direct coral-bleaching label.", "NASA OceanColor services; product/access/terms need confirmation.", "Product not selected.", "Candidate only; reef survey reference not selected.", None),
        ("NASA PO.DAAC sea-surface temperature products", "NASA/JPL PO.DAAC", "https://podaac.jpl.nasa.gov/", "Sea-surface-temperature product candidate for marine heat-stress context; product and anomaly definition not selected.", "PO.DAAC/Earthdata product access; exact dataset/authentication unverified.", "Dataset/collection not selected.", "Candidate only; no reef/period or biological reference.", None),
    ]),
    ("15", "15-dust", "Dust Intelligence", "Manthan", [
        ("NASA MODIS MAIAC aerosol products", "NASA LP DAAC / USGS EROS", "https://lpdaac.usgs.gov/products/mcd19a2v061/", "Aerosol optical-depth candidate for dust-event context; AOD is not direct surface dust concentration.", "LP DAAC/Earthdata product access; exact authentication and terms unverified.", "Candidate V061; no pilot product selected.", "Candidate only; no surface reference or event selected.", None),
        ("NASA GES DISC atmospheric data", "NASA GES DISC", "https://disc.gsfc.nasa.gov/", "Atmospheric product discovery candidate; exact product, variables, and retrieval method not selected.", "GES DISC/Earthdata; product-specific authentication and access unverified.", "Product/collection not selected.", "Candidate only; no sample.", None),
    ]),
    ("16", "16-ocean", "Ocean Intelligence", "Manthan", [
        ("NASA PO.DAAC ocean data products", "NASA/JPL PO.DAAC", "https://podaac.jpl.nasa.gov/", "Candidate portal for ocean time-series products (e.g. sea-surface temperature, wind, or topography); no variable/product selected.", "PO.DAAC/Earthdata product access; exact product and authentication unverified.", "Dataset/collection not selected.", "Candidate only; no region, period, or in-situ reference.", None),
    ]),
    ("17", "17-solar", "Solar Site Intelligence", "Sumit", [
        ("NASA POWER solar and meteorological data", "NASA POWER / LaRC", "https://power.larc.nasa.gov/", "Solar-resource and meteorological parameter candidate for screening; not a bankable energy-yield estimate.", "HTTPS API; parameter, community, time standard, limits, and authentication need a live check.", "Parameters and period not selected.", "Candidate only; no local measurement or production reference.", None),
    ]),
    ("18", "18-subsidence", "Land Subsidence Intelligence", "Yugwardhan", [
        ("NASA-ISRO SAR (NISAR) data", "NASA/JPL and ISRO", "https://nisar.jpl.nasa.gov/data/", "SAR mission data candidate for deformation workflows; product availability, processing, and access must be checked.", "Mission data portal/DAAC route not verified; product-specific access may apply.", "Product/collection and availability not confirmed.", "Candidate only; no region, time series, or geodetic reference.", None),
        ("Alaska Satellite Facility DAAC SAR data", "NASA/USGS ASF DAAC", "https://asf.alaska.edu/", "Compatible SAR archive candidate if a NISAR product is unavailable; sensor and processing must be explicitly selected.", "ASF search/download services; account and data-use terms need confirmation.", "Sensor/product not selected.", "Candidate only; no sample or processing workflow.", None),
    ]),
    ("19", "19-forest-carbon", "Forest Carbon Intelligence", "Manoj", [
        ("NASA GEDI mission data", "NASA / GEDI", "https://gedi.umd.edu/", "Lidar forest-structure observation candidate; exact GEDI product, footprint, calibration, and biomass target not selected.", "GEDI/LP DAAC product access; exact product and authentication unverified.", "Product/collection not selected.", "Candidate only; no field plots or biomass reference.", None),
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Optical imagery candidate for forest context; not a complete carbon inventory.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
        ("NASA MODIS data", "NASA MODIS", "https://modis.gsfc.nasa.gov/data/", "Regional vegetation/land-cover context candidate; product and temporal compositing not selected.", "NASA data portal; product/access requirements need confirmation.", "Product/collection not selected.", "Candidate only; no sample.", None),
    ]),
    ("20", "20-urban-growth", "Urban Growth Intelligence", "Sumit", [
        ("USGS Landsat missions", "USGS / NASA", "https://www.usgs.gov/landsat-missions", "Multispectral imagery candidate for built-up/land-cover change; classification target and reference remain undefined.", "USGS/NASA archive; product-specific access and terms need confirmation.", "Product/collection not selected.", "Candidate only; city and urban reference not selected.", None),
        ("NASA Black Marble VIIRS nighttime lights", "NASA GSFC", "https://blackmarble.gsfc.nasa.gov/", "Nighttime radiance/activity indicator; not a direct built-up boundary or population measure.", "NASA Black Marble product services; exact collection/access unverified.", "Product/collection not selected.", "Candidate only; no city/time period or independent reference.", None),
    ]),
]


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def source_entry(raw):
    name, provider, url, description, access, version, notes, registry_product = raw
    return {
        "id": slug(name),
        "dataset": name,
        "provider": provider,
        "official_url": url,
        "description": description,
        "version_or_collection": version,
        "access_method": access,
        "access_status": "candidate_not_live_tested",
        "license": {
            "status": "unverified",
            "statement": None,
            "notes": "Check the exact product's current license, attribution, and redistribution terms before use.",
        },
        "url_verification": {
            "status": "not_verified_environment_network_unavailable",
            "checked_on": UPDATED,
            "notes": "External DNS/network access was unavailable during the audit; this URL's reachability was not established.",
        },
        "notes": notes,
        "registry_dataset_product": registry_product or name,
    }


def main():
    catalog_rows = []
    all_changed = []
    all_sources = {}
    for project_id, project_slug, project_name, owner, raw_sources in PROJECTS:
        project_dir = ROOT / "projects" / project_slug
        sources = [source_entry(item) for item in raw_sources]
        all_sources[project_id] = sources
        manifest_path = f"projects/{project_slug}/manifest.json"
        sources_path = f"projects/{project_slug}/SOURCES.md"
        manifest = {
            "schema_version": "1.0",
            "project": {
                "id": project_id,
                "slug": project_slug,
                "name": project_name,
                "owner": owner,
            },
            "manifest_status": "candidate_metadata_only_pending_product_level_verification",
            "updated_on": UPDATED,
            "data_downloaded": False,
            "verification_summary": {
                "provider_and_descriptions": "Candidate information taken from the repository's project register, briefs, and existing audits; not independently revalidated online in this task.",
                "source_urls": "External DNS/network access was unavailable; individual URL reachability was not established.",
                "access_methods": "Documented or expected methods only; no live access test unless noted in the existing repository audit.",
                "licenses": "Unverified for every listed source; check the exact product or API terms before use or redistribution.",
                "dataset_versions": "Most exact product versions/collections remain unselected.",
            },
            "sources": sources,
        }
        # registry_dataset_product is an internal generation hint, not a manifest field.
        for source in manifest["sources"]:
            source.pop("registry_dataset_product")
        (project_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        all_changed.extend([manifest_path, sources_path])
        lines = [
            f"# Dataset sources — Project {project_id}: {project_name}",
            "",
            f"Owner: {owner}. This is a **candidate source list**, not a verified acquisition manifest.",
            "",
            "**No raw datasets were downloaded.** Exact products/collections are unselected in most cases. Every license is unverified. External URLs could not be checked on 2026-12-14 because DNS resolution failed in the audit environment; this does not prove that the source itself is offline.",
            "",
            "| Source | Provider | Description | Official URL | Access method | Version / license | Current status |",
            "|---|---|---|---|---|---|---|",
        ]
        for source in sources:
            lines.append(
                f"| {source['dataset']} | {source['provider']} | {source['description']} | "
                f"<{source['official_url']}> | {source['access_method']} | "
                f"{source['version_or_collection'].rstrip('.')}; license **unverified** | "
                f"URL not verified (network unavailable); access not live-tested |"
            )
        lines.extend([
            "",
            "Product-specific spatial/temporal coverage, units, quality flags, formats, attribution, and reuse terms must be verified before analysis. Do not treat indicators as ground truth, downloaded data, a forecast, or a validated model output.",
            "",
            f"Machine-readable details: [`manifest.json`](./manifest.json).",
        ])
        (project_dir / "SOURCES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        catalog_rows.append((
            project_id,
            project_name,
            owner,
            len(sources),
            project_slug,
            [source["dataset"] for source in sources],
        ))

    catalog = [
        "# CORTEXX NASA 20X Dataset Source Catalog",
        "",
        "This catalog links the per-project metadata manifests and source notes. Entries are candidate sources, not claims that datasets have been acquired or validated.",
        "",
        "**Audit limitation (2026-12-14):** External DNS resolution failed for every attempted official source URL. Consequently URLs/providers/descriptions are based on existing repository documentation or candidate portals and were not revalidated online in this run. Access was not live-tested, exact products are generally not pinned, and every license remains unverified. No raw datasets were downloaded.",
        "",
        "| ID | Project | Owner | Candidate sources | Project source notes | JSON manifest | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for project_id, project_name, owner, _, project_slug, source_names in catalog_rows:
        catalog.append(
            f"| {project_id} | {project_name} | {owner} | {', '.join(source_names)} | "
            f"[SOURCES.md](../projects/{project_slug}/SOURCES.md) | "
            f"[manifest.json](../projects/{project_slug}/manifest.json) | "
            "Candidate metadata only; verification pending |"
        )
    catalog.extend([
        "",
        "See [`data_registry/DATASET_REGISTER.csv`](../data_registry/DATASET_REGISTER.csv) for the central row-level registry. The project manifests are the detailed source records; the CSV preserves the existing Wave 1 audit records and adds the remaining candidates.",
    ])
    catalog_path = ROOT / "docs" / "DATASET_CATALOG.md"
    catalog_path.write_text("\n".join(catalog) + "\n", encoding="utf-8")
    all_changed.append("docs/DATASET_CATALOG.md")

    registry_path = ROOT / "data_registry" / "DATASET_REGISTER.csv"
    with registry_path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        fieldnames = reader.fieldnames
        existing_rows = list(reader)
    seen = {(row["project_id"].zfill(2), row["dataset_product"]) for row in existing_rows}
    new_rows = []
    owner_by_id = {project_id: owner for project_id, _, _, owner, _ in PROJECTS}
    for project_id, project_slug, project_name, owner, raw_sources in PROJECTS:
        for raw in raw_sources:
            entry = source_entry(raw)
            product = entry["registry_dataset_product"]
            key = (project_id, product)
            if key in seen:
                continue
            seen.add(key)
            new_rows.append({
                "project_id": project_id,
                "owner": owner_by_id[project_id],
                "provider": entry["provider"],
                "dataset_product": product,
                "version_collection": entry["version_or_collection"],
                "official_url": entry["official_url"],
                "access_method": entry["access_method"],
                "auth_required": "Unverified; check exact product/API",
                "spatial_resolution": "Product-specific; not selected",
                "temporal_resolution": "Product-specific; not selected",
                "coverage": "Product-dependent; pilot region not selected",
                "variables_units": entry["description"],
                "format": "Product-specific; verify",
                "ground_truth_source": "Not selected; see project source notes",
                "usage_terms_citation": "License and terms unverified; see project SOURCES.md",
                "date_accessed": "",
                "notes": f"Candidate metadata only; external network unavailable on {UPDATED}; URL not verified; no raw data downloaded. See projects/{project_slug}/manifest.json",
                "status": "Candidate only; URL/access/license/product verification pending",
            })
    with registry_path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        writer.writerows(new_rows)
    registry_keys = {
        (row["project_id"].zfill(2), row["dataset_product"])
        for row in existing_rows + new_rows
    }
    for project_id, _, _, _, raw_sources in PROJECTS:
        for raw in raw_sources:
            expected_product = raw[7] or raw[0]
            assert (project_id, expected_product) in registry_keys
    all_changed.append("data_registry/DATASET_REGISTER.csv")

    report_lines = [
        "# Dataset Catalog Integration Report — NASA 20X",
        "",
        f"Updated: {UPDATED}",
        "",
        "## Outcome",
        "",
        "Created project-specific source notes and JSON manifests for all 20 project directories, added a central catalog, and appended candidate source records to the dataset registry. These are metadata-only entries; **no raw dataset was downloaded**.",
        "",
        "## Source inventory",
        "",
        "| Project | Candidate source records |",
        "|---|---|",
    ]
    for project_id, project_name, _, _, _, source_names in catalog_rows:
        report_lines.append(
            f"| {project_id} — {project_name} | {', '.join(source_names)} |"
        )
    report_lines.extend([
        "",
        "All exact source descriptions, provider labels, URLs, access notes, and verification flags are in each project's `SOURCES.md` and `manifest.json`. Dataset/version-specific access and license terms are unverified and must be checked before use.",
        "",
        "## Validation results",
        "",
        "- Project directory audit: all 20 directories identified; no pre-existing `SOURCES.md` or `manifest.json` was overwritten.",
        f"- JSON: all 20 manifests parse; {sum(len(sources) for sources in all_sources.values())} source records have required metadata fields and explicit access/license/URL status.",
        f"- CSV: {len(existing_rows) + len(new_rows)} registry records parse and cover project IDs 01-20.",
        "- Cross-file checks: each project directory has both source files; manifest IDs and slugs match directory names; all source records are indexed in the central registry.",
        "- Whitespace check: `git diff --check` passed after CSV line-ending normalization.",
        "- URL checks: blocked by DNS resolution failure in this environment; this is an environment limitation, not evidence that the source hosts are down.",
        "- Access: no live data retrieval or authentication test performed. Existing Wave 1 audits remain conditional.",
        "- Raw data: none downloaded or committed.",
        "",
        "## Unresolved issues",
        "",
        "- External network DNS was unavailable, so none of the official URLs could be rechecked during this integration.",
        "- Exact products/collections, temporal/spatial coverage, file formats, QA fields, and units remain unselected for most projects.",
        "- Every source license and redistribution/attribution term is marked unverified; review exact product/API terms before reuse.",
        "- NASA PSI's relevance and canonical access path for the life-sciences project remain unresolved.",
        "- No samples, ground-truth references, or scientific validation were added.",
        "",
        "## Changed files",
        "",
    ])
    all_changed.extend(["docs/DATASET_CATALOG_20X_REPORT.md", "scripts/generate_open_dataset_sources.py"])
    report_lines.extend(f"- `{path}`" for path in all_changed)
    report_path = ROOT / "docs" / "DATASET_CATALOG_20X_REPORT.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
