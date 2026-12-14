"""On-demand PDF reports for Tanita clinical measurements."""

import re
from datetime import datetime
from html import escape
from math import isfinite
from typing import Iterable

from app.core.config import get_settings
from app.models.clinic import Clinic
from app.models.tanita import TanitaMeasurement
from app.models.user import Patient
from app.schemas.tanita import (
    TANITA_METRIC_CATALOG,
    TANITA_SEGMENTAL_CATALOG,
)
from app.services.pdfs import render_pdf


_REPORT_CSS = """
<style>
.tanita-title { margin: 0 0 4px; font-size: 19pt; color: #1e3a8a; }
.tanita-subtitle { margin: 0 0 16px; color: #64748b; font-size: 9pt; }
.identity { margin: 14px 0; padding: 10px 12px; background: #f8fafc; border-left: 3px solid #2563eb; }
.identity p { margin: 3px 0; }
.section-title { margin-top: 20px; color: #1e3a8a; }
.tanita-table { margin-top: 8px; font-size: 9pt; }
.tanita-table th { background: #eff6ff; color: #1e3a8a; }
.tanita-table td { vertical-align: top; }
.meta { margin-top: 16px; padding: 10px; background: #f8fafc; font-size: 8pt; color: #475569; }
.chart { margin: 12px 0 20px; page-break-inside: avoid; }
.chart h3 { margin: 0 0 4px; font-size: 10pt; }
.chart svg { width: 100%; height: auto; }
.disclaimer { margin-top: 18px; color: #64748b; font-size: 8pt; }
.tanita-footer { margin-top: 22px; padding-top: 8px; border-top: 1px solid #e2e8f0; text-align: center; color: #64748b; font-size: 7pt; }
</style>
"""


def _escaped(value: object) -> str:
    return escape(str(value), quote=True)


def _format_datetime(value: datetime | None) -> str:
    return value.strftime("%d/%m/%Y %H:%M") if value else "—"


def _format_value(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return _escaped(value)
    if isinstance(value, (int, float)):
        if not isfinite(float(value)):
            return "—"
        return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return _escaped(value)


def _color(clinic: Clinic) -> str:
    value = clinic.primary_color or "#1e40af"
    if not value.startswith("#"):
        value = f"#{value}"
    return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else "#1e40af"


def _clinic_header(clinic: Clinic, title: str) -> str:
    clinic_name = clinic.name or clinic.legal_name or "Clínica"
    contact = [part for part in (clinic.address, clinic.phone, clinic.email) if part]
    contact_html = " · ".join(_escaped(part) for part in contact)
    color = _color(clinic)
    return f"""
    <div class="header-bar" style="background:{color}"></div>
    <header class="header">
      <div class="header-text">
        <div class="header-title" style="color:{color}">{_escaped(clinic_name)}</div>
        <div class="header-subtitle">{_escaped(title)}</div>
      </div>
      <div class="header-date">Generado el {_format_datetime(datetime.now())}</div>
    </header>
    {f'<div class="contact-line">{contact_html}</div>' if contact_html else ''}
    """


def _patient_identity(patient: Patient) -> str:
    name = patient.full_name or patient.email or f"Paciente #{patient.id}"
    return f"""
    <section class="identity">
      <p><strong>Paciente:</strong> {_escaped(name)}</p>
      <p><strong>Identificador:</strong> {patient.id}</p>
      <p><strong>Email:</strong> {_escaped(patient.email or '—')}</p>
      <p><strong>Teléfono:</strong> {_escaped(patient.phone or '—')}</p>
    </section>
    """


def _metric_rows(
    values: dict[str, object],
    catalog: dict[str, dict[str, object]],
) -> list[str]:
    rows = []
    for key, definition in catalog.items():
        if key not in values:
            continue
        unit = definition.get("unit")
        rows.append(
            "<tr>"
            f"<td>{_escaped(definition['label'])}</td>"
            f"<td>{_format_value(values[key])}</td>"
            f"<td>{_escaped(unit) if unit else '—'}</td>"
            "</tr>"
        )
    return rows


def render_tanita_measurement_pdf(
    measurement: TanitaMeasurement,
    patient: Patient,
    clinic: Clinic,
) -> bytes:
    rows = _metric_rows(measurement.metrics or {}, TANITA_METRIC_CATALOG)
    rows.extend(_metric_rows(measurement.segmental_metrics or {}, TANITA_SEGMENTAL_CATALOG))
    table_rows = "".join(rows) or '<tr><td colspan="3">Sin métricas registradas.</td></tr>'
    source = "Importación CSV Tanita" if measurement.source == "csv" else "Registro manual"
    if measurement.source_row_number:
        source += f" · fila {_format_value(measurement.source_row_number)}"
    author_name = getattr(measurement.created_by, "full_name", None) or f"Usuario #{measurement.created_by_id}"
    correction_html = ""
    if measurement.corrected_at:
        correction_name = (
            getattr(measurement.corrected_by, "full_name", None)
            or f"Usuario #{measurement.corrected_by_id}"
        )
        correction_html = (
            f"<p><strong>Corrección:</strong> {_format_datetime(measurement.corrected_at)}"
            f" · {_escaped(correction_name)}</p>"
        )

    html = f"""
    {_REPORT_CSS}
    {_clinic_header(clinic, 'Ficha de medición Tanita')}
    {_patient_identity(patient)}
    <h1 class="tanita-title">Ficha de composición corporal</h1>
    <p class="tanita-subtitle">Medición del {_format_datetime(measurement.measured_at)}</p>
    <table class="tanita-table">
      <thead><tr><th>Métrica</th><th>Valor</th><th>Unidad</th></tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
    <section class="meta">
      <p><strong>Procedencia:</strong> {_escaped(source)}</p>
      <p><strong>Registrada:</strong> {_format_datetime(measurement.created_at)} · {_escaped(author_name)}</p>
      {correction_html}
    </section>
    <p class="disclaimer">Informe descriptivo de mediciones; no constituye un diagnóstico ni sustituye la valoración profesional.</p>
    <div class="tanita-footer">{_escaped(get_settings().APP_BRAND_NAME)} · Historia clínica</div>
    """
    return render_pdf(html)


def _numeric_series(
    measurements: Iterable[TanitaMeasurement],
    metric_key: str,
) -> list[tuple[datetime, float]]:
    source_name = "segmental_metrics" if metric_key in TANITA_SEGMENTAL_CATALOG else "metrics"
    values: list[tuple[datetime, float]] = []
    for measurement in measurements:
        value = (getattr(measurement, source_name) or {}).get(metric_key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if isfinite(float(value)):
            values.append((measurement.measured_at, float(value)))
    return sorted(values, key=lambda item: item[0])


def available_tanita_series(measurements: Iterable[TanitaMeasurement]) -> list[str]:
    materialized = list(measurements)
    numeric_keys = [
        key
        for key, definition in TANITA_METRIC_CATALOG.items()
        if definition["kind"] == "number"
    ] + list(TANITA_SEGMENTAL_CATALOG)
    return [key for key in numeric_keys if _numeric_series(materialized, key)]


def _series_definition(metric_key: str) -> dict[str, object]:
    if metric_key in TANITA_METRIC_CATALOG:
        definition = TANITA_METRIC_CATALOG[metric_key]
        if definition["kind"] != "number":
            raise ValueError(f"La métrica {metric_key} no tiene una serie numérica.")
        return definition
    if metric_key in TANITA_SEGMENTAL_CATALOG:
        return TANITA_SEGMENTAL_CATALOG[metric_key]
    raise ValueError(f"Métrica Tanita no reconocida: {metric_key}.")


def _chart_svg(
    points: list[tuple[datetime, float]],
    label: str,
    unit: str | None,
) -> str:
    width, height = 640, 210
    values = [value for _, value in points]
    low, high = min(values), max(values)
    value_range = high - low or 1.0
    coordinates = []
    for index, (measured_at, value) in enumerate(points):
        x = 40 + (index * (width - 80) / max(len(points) - 1, 1))
        y = height - 34 - ((value - low) / value_range) * (height - 68)
        coordinates.append((x, y, measured_at, value))
    polyline = " ".join(f"{x:.2f},{y:.2f}" for x, y, _, _ in coordinates)
    circles = "".join(
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="#2563eb">'
        f"<title>{_escaped(_format_datetime(measured_at))}: {_escaped(_format_value(value))}"
        f"{f' {_escaped(unit)}' if unit else ''}</title></circle>"
        for x, y, measured_at, value in coordinates
    )
    return f"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Evolución de {_escaped(label)}">
      <line x1="40" y1="16" x2="40" y2="{height - 34}" stroke="#94a3b8" />
      <line x1="40" y1="{height - 34}" x2="{width - 40}" y2="{height - 34}" stroke="#94a3b8" />
      <polyline points="{polyline}" fill="none" stroke="#2563eb" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" />
      {circles}
      <text x="40" y="14" font-size="11" fill="#475569">{_escaped(_format_value(high))}{f' {_escaped(unit)}' if unit else ''}</text>
      <text x="40" y="{height - 4}" font-size="11" fill="#475569">{_escaped(_format_value(low))}{f' {_escaped(unit)}' if unit else ''}</text>
    </svg>
    """


def render_tanita_trend_pdf(
    measurements: list[TanitaMeasurement],
    patient: Patient,
    clinic: Clinic,
    metric_keys: list[str],
) -> bytes:
    if not measurements:
        raise ValueError("No hay mediciones Tanita para informar.")
    if not metric_keys:
        available = available_tanita_series(measurements)
        preferred = [key for key in ("weight", "body_fat_pct", "muscle_mass") if key in available]
        metric_keys = preferred or available[:3]
    metric_keys = list(dict.fromkeys(metric_keys))
    if len(metric_keys) > 6:
        raise ValueError("Selecciona como máximo seis series para el informe.")
    for metric_key in metric_keys:
        _series_definition(metric_key)
    metric_keys = [
        metric_key for metric_key in metric_keys
        if _numeric_series(measurements, metric_key)
    ]
    if not metric_keys:
        raise ValueError("No hay valores disponibles para las series seleccionadas.")

    charts = []
    for metric_key in metric_keys:
        definition = _series_definition(metric_key)
        points = _numeric_series(measurements, metric_key)
        if not points:
            continue
        label = str(definition["label"])
        unit = definition.get("unit")
        unit_value = str(unit) if unit else None
        charts.append(
            f'<section class="chart"><h3>{_escaped(label)}{f" ({_escaped(unit_value)})" if unit_value else ""}</h3>'
            f"{_chart_svg(points, label, unit_value)}</section>"
        )
    table_headers = "".join(
        f"<th>{_escaped(_series_definition(key)['label'])}</th>" for key in metric_keys
        if _numeric_series(measurements, key)
    )
    table_rows = []
    for measurement in sorted(measurements, key=lambda item: item.measured_at):
        values = []
        for key in metric_keys:
            definition = _series_definition(key)
            source = measurement.segmental_metrics if key in TANITA_SEGMENTAL_CATALOG else measurement.metrics
            if _numeric_series([measurement], key):
                value = source.get(key)
                unit = definition.get("unit")
                values.append(
                    f"<td>{_format_value(value)}{f' {_escaped(unit)}' if unit else ''}</td>"
                )
            else:
                values.append("<td>—</td>")
        table_rows.append(
            f"<tr><td>{_format_datetime(measurement.measured_at)}</td>{''.join(values)}</tr>"
        )
    selected_count = len(charts)
    date_range = (
        f"{_format_datetime(min(m.measured_at for m in measurements))} — "
        f"{_format_datetime(max(m.measured_at for m in measurements))}"
    )
    html = f"""
    {_REPORT_CSS}
    {_clinic_header(clinic, 'Informe gráfico de evolución Tanita')}
    {_patient_identity(patient)}
    <h1 class="tanita-title">Evolución de mediciones</h1>
    <p class="tanita-subtitle">{len(measurements)} mediciones · {selected_count} series · {date_range}</p>
    {''.join(charts)}
    <h2 class="section-title">Valores incluidos</h2>
    <table class="tanita-table">
      <thead><tr><th>Fecha</th>{table_headers}</tr></thead>
      <tbody>{''.join(table_rows)}</tbody>
    </table>
    <p class="disclaimer">Informe descriptivo de mediciones y tendencias; no constituye un diagnóstico ni sustituye la valoración profesional. Las unidades segmentales no indicadas por el archivo de origen se muestran sin unidad.</p>
    <div class="tanita-footer">{_escaped(get_settings().APP_BRAND_NAME)} · Historia clínica</div>
    """
    return render_pdf(html)