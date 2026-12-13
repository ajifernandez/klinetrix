"""Pure parsing and preview helpers for Tanita CSV exports."""

import csv
import io
import math
import re
import unicodedata
from datetime import datetime, timezone
from typing import Iterable

from app.schemas.tanita import (
    TANITA_METRIC_CATALOG,
    TanitaDuplicateCandidate,
    TanitaImportIssue,
    TanitaImportPreview,
    TanitaImportPreviewRow,
)


DATE_ALIASES = ("date", "fecha", "measurement date", "record date")
TIME_ALIASES = ("time", "hora", "measurement time", "record time")
DATETIME_ALIASES = (
    "datetime",
    "timestamp",
    "date time",
    "fecha hora",
    "measurement datetime",
)
MISSING_VALUES = {"", "nan", "none", "null", "n/a", "na", "-"}


def normalize_label(value: object) -> str:
    normalized = (
        unicodedata.normalize("NFKD", str(value))
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    normalized = normalized.lower().strip().replace("%", " pct ")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def parse_numeric_value(value: object) -> float | None:
    text = str(value if value is not None else "").strip()
    text = text.replace("−", "-").replace("\u00a0", " ")
    if text.lower() in MISSING_VALUES:
        return None
    text = re.sub(r"[^0-9,.+\-]", "", text.replace(" ", ""))
    if text in {"", "-", "+", ".", ",", "-.", "-,", "+.", "+,"}:
        return None

    if "," in text and "." in text:
        decimal_separator = "," if text.rfind(",") > text.rfind(".") else "."
        thousands_separator = "." if decimal_separator == "," else ","
        text = text.replace(thousands_separator, "").replace(decimal_separator, ".")
    elif "," in text:
        if text.count(",") > 1:
            if not re.fullmatch(r"[+-]?\d{1,3}(,\d{3})+", text):
                return None
            text = text.replace(",", "")
        else:
            text = text.replace(",", ".")
    elif text.count(".") > 1:
        if not re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+", text):
            return None
        text = text.replace(".", "")

    if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text):
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def parse_datetime_value(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    iso_text = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    try:
        return datetime.fromisoformat(iso_text)
    except ValueError:
        pass

    formats = (
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y %H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y/%m/%d %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%Y-%m-%d",
        "%m/%d/%Y",
    )
    for date_format in formats:
        try:
            return datetime.strptime(text, date_format)
        except ValueError:
            continue
    return None


def _decode_csv(file_bytes: bytes) -> str:
    if not file_bytes:
        raise ValueError("El archivo CSV está vacío.")
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo decodificar el archivo CSV.")


def _column_match_score(column: str, aliases: Iterable[str]) -> int:
    normalized_column = normalize_label(column)
    best_score = 0
    for alias in aliases:
        normalized_alias = normalize_label(alias)
        if normalized_column == normalized_alias:
            score = 100
        elif normalized_column.startswith(normalized_alias):
            score = 85
        elif normalized_alias in normalized_column:
            score = 70
        elif set(normalized_alias.split()).issubset(set(normalized_column.split())):
            score = 60
        else:
            score = 0
        best_score = max(best_score, score)
    return best_score


def _skip_standard_metric(metric_key: str, normalized_column: str) -> bool:
    is_segmental = any(
        token in normalized_column
        for token in ("arm", "brazo", "leg", "pierna", "trunk", "tronco")
    )
    if metric_key in {"body_fat_pct", "muscle_mass"} and is_segmental:
        return True
    if metric_key == "body_fat_pct" and "visceral" in normalized_column:
        return True
    if metric_key == "weight" and any(
        token in normalized_column for token in ("target", "goal", "ideal")
    ):
        return True
    return False


def _find_best_column(columns: list[str], aliases: Iterable[str], metric_key: str | None = None) -> str | None:
    best_column = None
    best_score = 0
    for column in columns:
        normalized = normalize_label(column)
        if metric_key and _skip_standard_metric(metric_key, normalized):
            continue
        score = _column_match_score(column, aliases)
        if score > best_score:
            best_column = column
            best_score = score
    return best_column


def _header_score(row: list[str]) -> int:
    columns = [column.strip() for column in row if column.strip()]
    if not columns:
        return -1
    recognized = 0
    date_aliases = DATE_ALIASES + TIME_ALIASES + DATETIME_ALIASES
    if any(_column_match_score(column, date_aliases) for column in columns):
        recognized += 1
    for metric_key, config in TANITA_METRIC_CATALOG.items():
        if any(
            _column_match_score(column, config["aliases"]) > 0
            and not _skip_standard_metric(metric_key, normalize_label(column))
            for column in columns
        ):
            recognized += 1
    if len(columns) >= 4:
        recognized += 1
    return recognized


def _read_csv_records(text: str) -> tuple[list[list[str]], int]:
    try:
        sniffed = csv.Sniffer().sniff("\n".join(text.splitlines()[:12]), delimiters=";,\t").delimiter
    except csv.Error:
        sniffed = None
    delimiters = [sniffed] if sniffed else []
    delimiters.extend(delimiter for delimiter in (";", ",", "\t") if delimiter not in delimiters)

    candidates: list[tuple[int, int, list[list[str]], int]] = []
    for preference, delimiter in enumerate(delimiters):
        try:
            records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True))
        except csv.Error:
            continue
        best_index = -1
        best_score = -1
        for index, row in enumerate(records[:12]):
            if len(row) < 2 or (row and row[0].strip().lower().startswith("sep=")):
                continue
            score = _header_score(row)
            if score > best_score:
                best_index, best_score = index, score
        if best_index >= 0 and best_score > 0:
            candidates.append((best_score, -preference, records, best_index))
    if not candidates:
        raise ValueError("No se encontró una cabecera Tanita reconocible en el CSV.")
    _, _, records, header_index = max(candidates, key=lambda candidate: (candidate[0], candidate[1]))
    return records, header_index


def _deduplicate_columns(columns: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for column in columns:
        base = column.strip() or "columna"
        count = seen.get(base, 0)
        result.append(base if count == 0 else f"{base}_{count + 1}")
        seen[base] = count + 1
    return result


def _segmental_columns(columns: list[str]) -> dict[str, str]:
    segments: dict[str, str] = {}
    for column in columns:
        normalized = normalize_label(column)
        part = next(
            (
                key
                for key, tokens in (
                    ("arm", ("arm", "brazo")),
                    ("leg", ("leg", "pierna")),
                    ("trunk", ("trunk", "tronco")),
                )
                if any(token in normalized for token in tokens)
            ),
            None,
        )
        if part is None:
            continue
        if any(token in normalized for token in ("left", "izq", "izquierda")):
            side = "left"
        elif any(token in normalized for token in ("right", "der", "derecha")):
            side = "right"
        elif part == "trunk":
            side = "center"
        else:
            continue

        if "muscle" in normalized or "masa muscular" in normalized:
            family = "muscle"
        elif "fat" in normalized or "grasa" in normalized:
            family = "fat"
        else:
            continue
        segments[f"{family}_{part}_{side}"] = column
    return segments


def _datetime_key(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat()


def _existing_measurement_fields(measurement: object) -> tuple[int | None, datetime | None]:
    if isinstance(measurement, dict):
        return measurement.get("id"), measurement.get("measured_at")
    return getattr(measurement, "id", None), getattr(measurement, "measured_at", None)


def preview_tanita_csv(
    file_bytes: bytes,
    existing_measurements: Iterable[object] = (),
) -> TanitaImportPreview:
    """Parse an export without persisting the uploaded file or its measurements."""
    text = _decode_csv(file_bytes)
    records, header_index = _read_csv_records(text)
    headers = _deduplicate_columns(records[header_index])
    columns = [column for column in headers if not column.startswith("Unnamed")]
    if not columns:
        raise ValueError("El CSV no contiene columnas utilizables.")

    datetime_column = _find_best_column(columns, DATETIME_ALIASES, "datetime")
    date_column = _find_best_column(columns, DATE_ALIASES, "date")
    time_column = _find_best_column(columns, TIME_ALIASES, "time")
    if not datetime_column and not date_column:
        raise ValueError("No se encontró una columna de fecha reconocible en el CSV.")

    metric_columns = {
        key: _find_best_column(columns, config["aliases"], key)
        for key, config in TANITA_METRIC_CATALOG.items()
    }
    segment_columns = _segmental_columns(columns)
    if not any(metric_columns.values()) and not segment_columns:
        raise ValueError("No se identificaron métricas Tanita reconocibles en el CSV.")

    issues: list[TanitaImportIssue] = []
    parsed_rows: list[TanitaImportPreviewRow] = []
    header_width = len(headers)
    for record_index, raw_row in enumerate(records[header_index + 1 :], start=header_index + 2):
        if not any(value.strip() for value in raw_row):
            continue
        if len(raw_row) > header_width and any(value.strip() for value in raw_row[header_width:]):
            issues.append(
                TanitaImportIssue(
                    row_number=record_index,
                    message="La fila tiene más valores que columnas en la cabecera.",
                )
            )
            continue
        row_values = raw_row[:header_width] + [""] * max(0, header_width - len(raw_row))
        values = dict(zip(headers, row_values))

        if datetime_column:
            measured_at = parse_datetime_value(values.get(datetime_column))
        else:
            date_text = values.get(date_column, "")
            if time_column and values.get(time_column, "").strip():
                date_text = f"{date_text} {values[time_column]}"
            measured_at = parse_datetime_value(date_text)
        if measured_at is None:
            issues.append(
                TanitaImportIssue(
                    row_number=record_index,
                    message="La fecha de medición está vacía o no se pudo interpretar.",
                )
            )
            continue

        metrics: dict[str, float | str] = {}
        row_errors: list[str] = []
        for metric_key, column in metric_columns.items():
            if not column:
                continue
            raw_value = values.get(column, "").strip()
            if raw_value.lower() in MISSING_VALUES:
                continue
            if TANITA_METRIC_CATALOG[metric_key]["kind"] == "text":
                metrics[metric_key] = raw_value
                continue
            number = parse_numeric_value(raw_value)
            if number is None:
                row_errors.append(f"{TANITA_METRIC_CATALOG[metric_key]['label']}: valor no numérico")
            else:
                metrics[metric_key] = number

        segmental_metrics: dict[str, float] = {}
        for metric_key, column in segment_columns.items():
            raw_value = values.get(column, "").strip()
            if raw_value.lower() in MISSING_VALUES:
                continue
            number = parse_numeric_value(raw_value)
            if number is None:
                row_errors.append(f"{column}: valor no numérico")
            else:
                segmental_metrics[metric_key] = number

        if row_errors:
            issues.append(TanitaImportIssue(row_number=record_index, message="; ".join(row_errors)))
            continue
        if not metrics and not segmental_metrics:
            issues.append(
                TanitaImportIssue(
                    row_number=record_index,
                    message="La fila no contiene ninguna métrica Tanita con valor.",
                )
            )
            continue

        parsed_rows.append(
            TanitaImportPreviewRow(
                row_number=record_index,
                measured_at=measured_at,
                metrics=metrics,
                segmental_metrics=segmental_metrics,
            )
        )

    existing_by_datetime: dict[str, int | None] = {}
    for measurement in existing_measurements:
        measurement_id, measured_at = _existing_measurement_fields(measurement)
        if isinstance(measured_at, datetime):
            existing_by_datetime.setdefault(_datetime_key(measured_at), measurement_id)

    duplicates: list[TanitaDuplicateCandidate] = []
    first_row_by_datetime: dict[str, int] = {}
    for row in parsed_rows:
        key = _datetime_key(row.measured_at)
        if key in first_row_by_datetime:
            duplicates.append(
                TanitaDuplicateCandidate(
                    row_number=row.row_number,
                    measured_at=row.measured_at,
                    matched_row_number=first_row_by_datetime[key],
                )
            )
        elif key in existing_by_datetime:
            duplicates.append(
                TanitaDuplicateCandidate(
                    row_number=row.row_number,
                    measured_at=row.measured_at,
                    candidate_measurement_id=existing_by_datetime[key],
                )
            )
        first_row_by_datetime.setdefault(key, row.row_number)

    if not parsed_rows and not issues:
        issues.append(
            TanitaImportIssue(message="El CSV no contiene filas con mediciones Tanita.")
        )

    return TanitaImportPreview(
        rows=parsed_rows,
        issues=issues,
        duplicate_candidates=duplicates,
    )