"""Create synthetic, per-sector Klinetrix PDFs from the approved dossier captures."""

import argparse
import json
from html import escape
from pathlib import Path

from weasyprint import HTML


ROOT = Path(__file__).resolve().parents[1]
DOSSIER_ROOT = ROOT / "docs" / "dossier-cliente"
CAPTURE_ROOT = DOSSIER_ROOT / "capturas" / "18-client-dossier.cy.ts"
OUTPUT_ROOT = DOSSIER_ROOT / "pdf"
MANIFEST_PATH = DOSSIER_ROOT / "sector-catalog.json"

MODULE_NAMES = {
    "agenda_by_practitioner": "Agenda por profesional",
    "agenda_by_chair": "Agenda por gabinete/sillón",
    "clinical_notes": "Notas clínicas",
    "prescriptions": "Prescripciones",
    "standard_billing": "Facturación estándar",
    "digital_consents": "Consentimientos digitales",
    "multi_site": "Multi-sede",
    "odontogram": "Odontograma",
    "periodontogram": "Periodontograma",
    "dental_treatment_plans": "Planes de tratamiento dental",
    "installment_billing": "Facturación fraccionada",
    "nutrition_followup": "Seguimiento nutricional",
    "tanita_measurements": "Mediciones Tanita",
    "therapy_management": "Episodios, objetivos y sesiones terapéuticas",
    "audiology_assessments": "Valoraciones audiológicas",
    "session_bonos": "Bonos de sesiones",
    "body_map": "Mapa corporal",
    "evolution_notes": "Notas de evolución especializadas",
    "before_after_photos": "Fotografías de antes/después",
    "treatment_packages": "Paquetes de tratamientos",
    "batch_traceability": "Trazabilidad de lotes",
    "therapy_notes_encrypted": "Notas terapéuticas cifradas",
    "podogram_biomechanics": "Podograma y biomecánica",
    "refraction_optometry": "Refracción y optometría",
}
AVAILABILITY_LABELS = {
    "available": "Perfil disponible",
    "pilot": "Perfil en piloto",
    "planned": "Perfil planificado",
}


def load_manifest() -> dict:
    with MANIFEST_PATH.open(encoding="utf-8") as source:
        return json.load(source)


def image_path(relative_id: str) -> Path:
    return CAPTURE_ROOT / f"{relative_id}.png"


def screenshot(relative_id: str, caption: str) -> str:
    path = image_path(relative_id)
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Missing dossier screenshot: {path}")
    return (
        f'<section class="capture"><h2>{escape(caption)}</h2>'
        f'<img src="{path.as_uri()}" alt="{escape(caption)}"></section>'
    )


def shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<style>
@page {{ size: A4; margin: 16mm 15mm 18mm; @bottom-center {{ content: "Klinetrix · dossier sintético · " counter(page); color: #64748b; font: 8pt Arial, sans-serif; }} }}
* {{ box-sizing: border-box; }}
body {{ color: #1e293b; font: 10pt/1.45 Arial, sans-serif; margin: 0; }}
h1 {{ color: #1e3a8a; font-size: 24pt; line-height: 1.15; margin: 0 0 6mm; }}
h2 {{ color: #1e3a8a; font-size: 14pt; margin: 0 0 4mm; }}
h3 {{ color: #334155; font-size: 10.5pt; margin: 5mm 0 2mm; }}
p {{ margin: 0 0 3mm; }}
.eyebrow {{ color: #2563eb; font-size: 8pt; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
.muted {{ color: #64748b; }}
.panel {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; margin: 4mm 0; padding: 5mm; }}
.pill {{ background: #eff6ff; border-radius: 999px; color: #1d4ed8; display: inline-block; font-size: 8pt; margin: 0 1mm 1mm 0; padding: 1.5mm 3mm; }}
.warning {{ background: #fffbeb; border-left: 3px solid #f59e0b; margin-top: 4mm; padding: 3mm 4mm; }}
table {{ border-collapse: collapse; margin: 3mm 0 5mm; width: 100%; }}
th, td {{ border-bottom: 1px solid #e2e8f0; padding: 2mm 2.5mm; text-align: left; vertical-align: top; }}
th {{ background: #f8fafc; color: #475569; font-size: 8pt; text-transform: uppercase; }}
.price {{ color: #1d4ed8; font-size: 17pt; font-weight: 700; }}
.capture {{ break-before: page; }}
.capture img {{ border: 1px solid #cbd5e1; display: block; height: auto; margin: 0 auto; max-height: 238mm; max-width: 100%; object-fit: contain; width: 100%; }}
.cover {{ align-items: flex-start; display: flex; flex-direction: column; min-height: 245mm; }}
.spacer {{ flex: 1; }}
</style></head><body>{body}</body></html>"""


def sector_pdf(sector: dict, manifest: dict) -> str:
    plan = manifest["plan_example"]
    catalog_addons = manifest["addons"]
    selected_addons = [catalog_addons[code] for code in sector["addons"]]
    estimated_total = plan["monthly_price_eur"] + sum(item["monthly_price_eur"] for item in selected_addons)
    implemented = [MODULE_NAMES.get(code, code) for code in sector["implemented_modules"]]
    planned = [MODULE_NAMES.get(code, code) for code in sector["planned_modules"]]
    availability = AVAILABILITY_LABELS.get(sector["availability"], sector["availability"])
    planned_html = "".join(f'<span class="pill">{escape(item)}</span>' for item in planned)
    planned_section = (
        f'<h3>Planificados, no disponibles como flujo especializado</h3><p>{planned_html}</p>'
        if planned
        else '<p class="muted">No se han indicado módulos especializados pendientes en este perfil.</p>'
    )
    addons_html = "".join(
        f'<tr><td>{escape(item["name"])}</td><td>{item["monthly_price_eur"]} €/mes'
        + (f' · {item["included_messages"]} incluidos, {item["excess_price_eur"]:.2f} €/mensaje adicional' if item.get("included_messages") else "")
        + "</td></tr>"
        for item in selected_addons
    )
    body = f"""<section class="cover">
<div class="eyebrow">Klinetrix · solución por vertical</div>
<h1>{escape(sector['label'])}</h1>
<p class="muted">{escape(sector['day_in_clinic'])}</p>
<div class="panel"><span class="pill">{escape(availability)}</span><p><strong>Perfil funcional:</strong> {escape(sector['practitioner'])} · {escape(sector['appointment'])} · {escape(sector['workspace'])}</p><p><strong>Equipo de ejemplo:</strong> {escape(plan['team'])}</p><p class="price">{estimated_total} €/mes</p><p class="muted">Estimación con el plan {escape(plan['name'])} ({plan['monthly_price_eur']} €/mes) y los complementos indicados; antes de IVA. No es una cotización.</p></div>
<h2>Módulos</h2><h3>Disponibles en las capturas</h3><p>{''.join(f'<span class="pill">{escape(item)}</span>' for item in implemented)}</p>
{planned_section}
<h2>Add-ons publicados</h2><table><thead><tr><th>Complemento</th><th>Precio</th></tr></thead><tbody>{addons_html}</tbody></table>
<div class="warning">{escape(sector['caveat'])} Los ejemplos contienen datos completamente sintéticos; no representan una consulta ni constituyen asesoramiento clínico.</div>
<div class="spacer"></div><p class="muted">Generado el {manifest['generated_at']} · Todos los precios mensuales son antes de IVA.</p></section>"""
    captures = [
        screenshot(f"sectores/{sector['code']}/01-agenda", f"Agenda de {sector['label']}"),
        screenshot(f"sectores/{sector['code']}/02-pacientes", f"Lista de pacientes · {sector['label']}"),
        screenshot(f"sectores/{sector['code']}/03-ficha", f"Ficha clínica · {sector['label']}"),
    ]
    if sector["code"] == "dental":
        captures.append(screenshot("sectores/dental/04-tratamiento", "Plan por fases y presupuesto dental"))
    if sector["code"] == "nutrition":
        captures.append(screenshot("sectores/nutrition/04-tanita", "Composición corporal y tendencia Tanita"))
    output = OUTPUT_ROOT / f"dossier-{sector['code']}.pdf"
    HTML(string=shell(f"Klinetrix · {sector['label']}", body + "".join(captures)), base_url=str(ROOT)).write_pdf(output)
    return str(output.relative_to(ROOT))


def general_pdf(manifest: dict) -> str:
    plan = manifest["plan_example"]
    catalog_addons = manifest["addons"]
    rows = []
    for sector in manifest["sectors"]:
        addons_total = sum(catalog_addons[code]["monthly_price_eur"] for code in sector["addons"])
        availability = AVAILABILITY_LABELS.get(sector["availability"], sector["availability"])
        rows.append(
            f"<tr><td>{escape(sector['label'])}</td><td>{escape(availability)}</td>"
            f"<td>{plan['name']}</td><td>{plan['monthly_price_eur'] + addons_total} €/mes*</td></tr>"
        )
    body = f"""<section class="cover">
<div class="eyebrow">Klinetrix · dossier de clínicas presenciales</div>
<h1>Diez verticales, una plataforma</h1>
<p class="muted">Resumen comercial y funcional por disciplina, con el estado de disponibilidad separado de las capacidades planificadas.</p>
<div class="panel"><h2>Oferta ilustrativa</h2><p><strong>{escape(plan['name'])}</strong> · {escape(plan['team'])} · {plan['monthly_price_eur']} €/mes antes de IVA.</p><p>Los add-ons publicados se seleccionan según la operación de cada clínica; las capacidades no implementadas se identifican como planificadas.</p></div>
<h2>Verticales y estado</h2><table><thead><tr><th>Disciplina</th><th>Estado del perfil</th><th>Plan de ejemplo</th><th>Base + add-ons elegidos</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p class="muted">*Cálculo orientativo con el equipo y complementos definidos por vertical en el catálogo del dossier. No es oferta contractual y no incluye IVA.</p>
<div class="warning">Las capturas usan datos ficticios. Los módulos planificados no están disponibles para uso clínico y no se prometen como funciones actuales.</div>
<div class="spacer"></div><p class="muted">Generado el {manifest['generated_at']}.</p></section>"""
    captures = [
        screenshot(screen_id, caption)
        for screen_id, caption in (
            ("01-home", "Portada"),
            ("75-public-solutions", "Soluciones por tipo de clínica"),
            ("76-public-pricing", "Planes y precios"),
            ("19-admin-dashboard", "Resumen de la clínica"),
            ("22-admin-invoices", "Facturación"),
            ("18-admin-patient-detail", "Ficha clínica del paciente"),
            ("57-patient-portal-home", "Portal del paciente"),
        )
    ]
    output = OUTPUT_ROOT / "dossier-general.pdf"
    HTML(string=shell("Klinetrix · dossier general", body + "".join(captures)), base_url=str(ROOT)).write_pdf(output)
    return str(output.relative_to(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sector", help="Generate one sector code, or 'all' (default: all)", default="all")
    args = parser.parse_args()
    manifest = load_manifest()
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    sectors = manifest["sectors"] if args.sector == "all" else [
        sector for sector in manifest["sectors"] if sector["code"] == args.sector
    ]
    if not sectors:
        parser.error(f"Unknown sector: {args.sector}")
    generated = [sector_pdf(sector, manifest) for sector in sectors]
    if args.sector == "all":
        generated.insert(0, general_pdf(manifest))
    print("\n".join(f"Generated {path}" for path in generated))


if __name__ == "__main__":
    main()