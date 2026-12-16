from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from .schemas import UrbanHeatAnalysisResponse


class VersionedRunStore:
    """In-memory and optional disk persistence for versioned Urban Heat analysis artifacts."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir
        self._runs: dict[str, UrbanHeatAnalysisResponse] = {}

    def save(self, result: UrbanHeatAnalysisResponse) -> str:
        self._runs[result.run_id] = result
        if self.base_dir is not None:
            self.base_dir.mkdir(parents=True, exist_ok=True)
            target = self.base_dir / f"{result.run_id}.json"
            target.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return result.run_id

    def get(self, run_id: str) -> UrbanHeatAnalysisResponse | None:
        if run_id in self._runs:
            return self._runs[run_id]
        if self.base_dir is not None:
            target = self.base_dir / f"{run_id}.json"
            if target.exists():
                loaded = UrbanHeatAnalysisResponse.model_validate_json(target.read_text(encoding="utf-8"))
                self._runs[run_id] = loaded
                return loaded
        return None


def serialize_cells_csv(result: UrbanHeatAnalysisResponse) -> str:
    """Export per-cell hotspot summary with provenance header comments."""
    buf = io.StringIO()
    buf.write(f"# project=05-urban-heat; run_id={result.run_id}; data_mode={result.provenance.data_mode}\n")
    buf.write(f"# retrieved_at_utc={result.provenance.retrieved_at_utc}; caveat=Skin_LST_degC_is_not_2m_air_temp\n")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "cell_id",
            "row",
            "col",
            "lat",
            "lon",
            "zone",
            "neighborhood",
            "valid_scenes",
            "hotspot_scenes",
            "persistence_ratio",
            "mean_lst_c",
            "max_lst_c",
            "mean_uhi_delta_c",
            "mean_ndvi",
            "mean_ndbi",
            "hotspot_score",
            "is_persistent_hotspot",
            "cluster_id",
        ]
    )
    for c in result.cell_summaries:
        writer.writerow(
            [
                c.cell_id,
                c.row,
                c.col,
                c.lat,
                c.lon,
                c.zone,
                c.neighborhood,
                c.valid_scenes,
                c.hotspot_scenes,
                c.persistence_ratio,
                c.mean_lst_c,
                c.max_lst_c,
                c.mean_uhi_delta_c,
                c.mean_ndvi,
                c.mean_ndbi,
                c.hotspot_score,
                c.is_persistent_hotspot,
                c.cluster_id if c.cluster_id is not None else "",
            ]
        )
    return buf.getvalue()


def serialize_cells_geojson(result: UrbanHeatAnalysisResponse) -> str:
    """Export per-cell UHI and hotspot diagnostics as a GeoJSON FeatureCollection (EPSG:4326)."""
    features = []
    for c in result.cell_summaries:
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [c.lon, c.lat]},
                "properties": c.model_dump(),
            }
        )
    collection = {
        "type": "FeatureCollection",
        "properties": {
            "run_id": result.run_id,
            "study_area_name": result.study_area_name,
            "provenance": result.provenance.model_dump(),
        },
        "features": features,
    }
    return json.dumps(collection, indent=2)
