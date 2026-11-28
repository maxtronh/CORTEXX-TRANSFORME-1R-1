"""FIRMS (Fire Information for Resource Management System) API connector.

Provides access to NASA FIRMS active fire detections from MODIS and VIIRS
sensors. Parsing is header-driven so both MODIS exports (``brightness`` /
``bright_t31``) and VIIRS exports (``bright_ti4`` / ``bright_ti5``) work.

The FIRMS area CSV endpoint requires a MAP_KEY:

    https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{AREA}/{DAY_RANGE}[/{DATE}]

Sprint 2.1.3 verifies the offline path only. Live retrieval is implemented
but UNVERIFIED in this environment; without a configured MAP_KEY, ``fetch()``
raises ``DataConfigError`` and directs callers to ``fetch_from_file()``.

FIRMS API documentation: https://firms.modaps.eosdis.nasa.gov/api/
FIRMS CSV schema: https://firms.modaps.eosdis.nasa.gov/content/academy/data_api/firms_api_use.html
"""

import csv
import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..exceptions import (
    DataConfigError,
    DataFetchError,
    DataIngestionError,
    DataParseError,
)
from .http_connector import HTTPConnector


class FIRESMODISVIIRSConnector:
    """FIRMS connector for MODIS and VIIRS active fire detections.

    The parser accepts either brightness column family. Confidence encoding
    is instrument-specific (MODIS: integer 0-100, VIIRS: ``l``/``n``/``h``)
    and is validated by the project pipeline, not by this connector.
    """

    BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area"
    DEFAULT_TIMEOUT = 30.0
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_BACKOFF_FACTOR = 1.5
    DEFAULT_USER_AGENT = "CORTEXX-TRANSFORMERS/FIRMS"
    MAP_KEY_ENV_VAR = "FIRMS_MAP_KEY"
    MAX_DAY_RANGE = 10

    REQUIRED_FIELDS = (
        "latitude",
        "longitude",
        "acq_date",
        "acq_time",
        "confidence",
        "daynight",
    )
    BRIGHTNESS_FIELDS = ("brightness", "bright_ti4")

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
        user_agent: str = DEFAULT_USER_AGENT,
        map_key: str | None = None,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.user_agent = user_agent

        resolved_key = map_key if map_key is not None else os.environ.get(self.MAP_KEY_ENV_VAR)
        self.map_key = resolved_key.strip() if resolved_key and resolved_key.strip() else None

        self._connector = HTTPConnector(
            source_name="firms",
            base_url=self.BASE_URL,
            timeout=timeout,
            max_retries=max_retries,
            backoff_factor=backoff_factor,
            user_agent=user_agent,
        )

    def parse_csv(self, text: str, *, synthetic: bool | None = None) -> dict[str, Any]:
        """Parse FIRMS CSV text into records without performing network I/O.

        Blank lines and ``#`` banner lines are skipped. Header names and values
        are stripped. Rows with missing values are preserved (with ``None`` for
        absent columns) so validation can flag them.

        Args:
            text: Raw FIRMS CSV text.
            synthetic: Explicit synthetic-data flag. A ``#`` banner containing
                "synthetic" (case-insensitive) always forces ``True``.

        Returns:
            Dictionary with records, record count, header, source metadata,
            retrieval timestamp, and the resolved synthetic flag.

        Raises:
            DataParseError: If no header row remains or the header is not a
                recognized FIRMS schema.
        """
        if not isinstance(text, str):
            raise DataParseError("FIRMS CSV payload must be text", raw_data=text)

        kept_lines: list[str] = []
        banner_lines: list[str] = []
        for line in text.lstrip("\ufeff").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                banner_lines.append(stripped)
                continue
            kept_lines.append(line)

        if not kept_lines:
            raise DataParseError(
                "FIRMS CSV payload contains no header row",
                raw_data=text[:500],
            )

        reader = csv.DictReader(
            io.StringIO("\n".join(kept_lines)),
            skipinitialspace=True,
            restkey="_extra",
            restval=None,
        )
        raw_header = reader.fieldnames or []
        header = [(name or "").strip() for name in raw_header]
        reader.fieldnames = header

        missing = [name for name in self.REQUIRED_FIELDS if name not in header]
        if missing:
            raise DataParseError(
                "CSV header is not a recognized FIRMS schema",
                raw_data=text[:500],
                details={"missing_fields": missing, "header": header},
            )

        records: list[dict[str, Any]] = []
        for row in reader:
            record: dict[str, Any] = {}
            for name in header:
                value = row.get(name)
                record[name] = value.strip() if isinstance(value, str) else value
            extra = row.get("_extra")
            if extra:
                record["_extra"] = [
                    value.strip() if isinstance(value, str) else value for value in extra
                ]
            records.append(record)

        banner_mentions_synthetic = any(
            "synthetic" in line.lower() for line in banner_lines
        )
        if banner_mentions_synthetic:
            resolved_synthetic = True
        elif synthetic is not None:
            resolved_synthetic = bool(synthetic)
        else:
            # Origin not declared and no banner: leave it unset so the
            # pipeline can fail closed instead of labeling data as REAL.
            resolved_synthetic = None

        return {
            "records": records,
            "record_count": len(records),
            "format": "csv",
            "header": header,
            "source": "FIRMS",
            "retrieval_timestamp": datetime.now(timezone.utc).isoformat(),
            "synthetic": resolved_synthetic,
        }

    def fetch_from_file(
        self,
        path: str | Path,
        *,
        synthetic: bool | None = None,
    ) -> dict[str, Any]:
        """Read and parse a FIRMS CSV file. This is the offline retrieval path."""
        file_path = Path(path)
        try:
            text = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise DataFetchError(
                f"Failed to read FIRMS file: {file_path}",
                details={"path": str(file_path), "error": str(exc)},
            ) from exc
        except UnicodeDecodeError as exc:
            raise DataParseError(
                f"FIRMS file is not valid UTF-8: {file_path}",
                details={"path": str(file_path), "error": str(exc)},
            ) from exc
        return self.parse_csv(text, synthetic=synthetic)

    def fetch(
        self,
        bbox: list[float] | None = None,
        *,
        source: str = "MODIS_NRT",
        area: str = "world",
        day_range: int = 1,
        date: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve FIRMS area CSV data over HTTP.

        The FIRMS area endpoint requires a MAP_KEY and uses path segments, not
        query parameters. Live retrieval is UNVERIFIED in Sprint 2.1.3; use
        :meth:`fetch_from_file` for offline work.

        Args:
            bbox: Optional ``[min_lon, min_lat, max_lon, max_lat]`` area.
            source: FIRMS source identifier, for example ``MODIS_NRT``.
            area: FIRMS area value, for example ``world``. Ignored when
                ``bbox`` is provided.
            day_range: Number of days to retrieve (1-10).
            date: Optional start date in ``YYYY-MM-DD`` format.

        Raises:
            DataConfigError: If no MAP_KEY is configured.
            DataFetchError: If the HTTP request fails. Error details omit the
                MAP_KEY so it is not written to logs.
        """
        if not self.map_key:
            raise DataConfigError(
                "FIRMS MAP_KEY is not configured; live retrieval is unavailable. "
                f"Set {self.MAP_KEY_ENV_VAR} or use fetch_from_file() for offline data.",
                key=self.MAP_KEY_ENV_VAR,
                details={"env_var": self.MAP_KEY_ENV_VAR, "offline_method": "fetch_from_file"},
            )

        area_value = self._resolve_area(bbox=bbox, area=area)
        source_value = self._validate_path_segment(source, "source")
        map_key_value = self._validate_path_segment(self.map_key, "map_key")

        if (
            not isinstance(day_range, int)
            or isinstance(day_range, bool)
            or not 1 <= day_range <= self.MAX_DAY_RANGE
        ):
            raise ValueError(
                f"day_range must be an integer between 1 and {self.MAX_DAY_RANGE}"
            )

        endpoint = f"csv/{map_key_value}/{source_value}/{area_value}/{day_range}"
        if date is not None:
            self._validate_date(date, "date")
            endpoint = f"{endpoint}/{date}"

        try:
            text = self._connector.fetch_text(
                params=None,
                endpoint=endpoint,
                accept="text/csv",
            )
        except DataIngestionError:
            # Do not chain or include the URL: the MAP_KEY is a path segment.
            raise DataFetchError(
                "FIRMS API request failed; live retrieval is unverified in Sprint 2.1.3",
                details={
                    "source": source_value,
                    "area": area_value,
                    "day_range": day_range,
                    "date": date,
                },
            ) from None

        return self.parse_csv(text, synthetic=False)

    def fetch_by_date_range(
        self,
        start_date: str,
        end_date: str,
        bbox: list[float] | None = None,
    ) -> dict[str, Any]:
        """Retrieve detections for an inclusive date range (maximum 10 days)."""
        self._validate_date(start_date, "start_date")
        self._validate_date(end_date, "end_date")
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
        if end < start:
            raise ValueError("end_date must be on or after start_date")
        day_range = (end - start).days + 1
        if day_range > self.MAX_DAY_RANGE:
            raise ValueError(
                f"FIRMS area API supports at most {self.MAX_DAY_RANGE} days per request"
            )
        return self.fetch(bbox=bbox, date=start_date, day_range=day_range)

    def fetch_by_date(
        self,
        date: str,
        bbox: list[float] | None = None,
    ) -> dict[str, Any]:
        """Retrieve detections for a single UTC date."""
        return self.fetch(bbox=bbox, date=date, day_range=1)

    def close(self) -> None:
        """Close the underlying HTTP connector."""
        self._connector.close()

    def _resolve_area(self, *, bbox: list[float] | None, area: str) -> str:
        if bbox is not None:
            if len(bbox) != 4:
                raise ValueError("bbox must be [min_lon, min_lat, max_lon, max_lat]")
            return ",".join(f"{float(value):.6f}" for value in bbox)
        return self._validate_path_segment(area, "area")

    @staticmethod
    def _validate_path_segment(value: str, label: str) -> str:
        text = str(value).strip()
        if not text or "/" in text or "\\" in text:
            raise ValueError(f"{label} must be a non-empty value without path separators")
        return text

    @staticmethod
    def _validate_date(value: str, label: str) -> None:
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid {label} format (expected YYYY-MM-DD): {value}"
            ) from exc
