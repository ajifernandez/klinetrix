"""HTML -> PDF documents with the clinic's logo and fiscal header."""
import base64
from datetime import datetime
from html import escape

from app.core.localization import format_currency, format_datetime, normalize_language, translate
from app.models.clinic import Clinic

# ---------------------------------------------------------------------------
# Shared CSS — unified across all clinic PDFs (matches pdf_clinica.py style)
# ---------------------------------------------------------------------------

SHARED_CSS = """
<style>
@page {
    size: A4;
    margin: 1.8cm 2cm 2.2cm 2cm;
    @bottom-center {
        content: "\\2014 Página " counter(page) " de " counter(pages) " \\2014";
        font-size: 7.5pt;
        color: #b0b8c4;
        font-family: 'Inter', Arial, sans-serif;
    }
}
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
    font-size: 9pt;
    line-height: 1.55;
    color: #1f2937;
}
/* --- Header bar --- */
.header-bar {
    height: 6px;
    margin-bottom: 18px;
    border-radius: 3px;
}
.header {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 10px;
}
.header-logo {
    width: 48px;
    height: 48px;
    flex-shrink: 0;
    border-radius: 50%;
}
.header-text { flex: 1; }
.header-title {
    font-size: 15pt;
    font-weight: 700;
    letter-spacing: -0.2px;
}
.header-subtitle {
    font-size: 8.5pt;
    color: #6b7280;
    margin-top: 1px;
    font-weight: 400;
}
.header-date {
    text-align: right;
    font-size: 7.5pt;
    color: #9ca3af;
    line-height: 1.4;
}
/* --- Contact line --- */
.contact-line {
    font-size: 7.5pt;
    color: #6b7280;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid #e5e7eb;
    letter-spacing: 0.2px;
}
/* --- Tables --- */
table { width: 100%; border-collapse: collapse; }
th { background: #f1f5f9; text-align: left; padding: 6px; font-size: 9pt; }
td { padding: 6px; border-bottom: 1px solid #e2e8f0; }
.r { text-align: right; }
.tot td { border: 0; font-weight: bold; }
/* --- Boxes --- */
.box { background: #f8fafc; border-radius: 6px; padding: 10px; margin-top: 14px; }
.muted { color: #64748b; font-size: 9pt; }
/* --- Section titles --- */
.section-title {
    font-size: 11pt;
    font-weight: 700;
    margin: 16px 0 10px;
    padding-bottom: 5px;
    letter-spacing: -0.1px;
}
.section-title::after {
    content: "";
    display: block;
    height: 2px;
    margin-top: 4px;
    border-radius: 1px;
}
/* --- Footer --- */
.footer-note {
    margin-top: 20px;
    text-align: center;
    font-size: 7pt;
    color: #b0b8c4;
    padding-top: 8px;
    border-top: 1px solid #f0f0f0;
}
</style>
"""


def _default_logo_svg(color: str) -> str:
    """Return a clean medical-cross SVG data-URI using the clinic's primary colour."""
    safe = color.lstrip("#") if color.startswith("#") else "1e40af"
    hex_color = color if color.startswith("#") else f"#{safe}"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
        f'<circle cx="24" cy="24" r="24" fill="{hex_color}"/>'
        '<rect x="21" y="12" width="6" height="24" rx="1.5" fill="white"/>'
        '<rect x="12" y="21" width="24" height="6" rx="1.5" fill="white"/>'
        '</svg>'
    )
    b64 = base64.b64encode(svg.encode()).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _clinic_logo_src(clinic: Clinic | None) -> str:
    """Return the clinic logo as a data-URI, or a generic medical-cross SVG."""
    if clinic and clinic.logo_data:
        mime = clinic.logo_mime or "image/svg+xml"
        b64 = base64.b64encode(clinic.logo_data).decode()
        return f"data:{mime};base64,{b64}"
    color = clinic.primary_color if clinic else None
    return _default_logo_svg(color or "#1e40af")


def _clinic_primary_color(clinic: Clinic | None) -> str:
    """Return the clinic's primary colour hex, defaulting to a professional blue."""
    if clinic and clinic.primary_color:
        c = clinic.primary_color
        if not c.startswith("#"):
            c = f"#{c}"
        return c
    return "#1e40af"


def _clinic_name(clinic: Clinic | None, language: str = "es") -> str:
    return (clinic.name or clinic.legal_name or translate("Clínica", language)) if clinic else translate("Clínica", language)


def _clinic_contact_parts(clinic: Clinic | None, language: str = "es") -> list[str]:
    if not clinic:
        return []
    parts = []
    if clinic.address:
        parts.append(clinic.address)
    if clinic.phone:
        parts.append(f"{translate('Teléfono', language)}: {clinic.phone}")
    if clinic.email:
        parts.append(clinic.email)
    return parts


def clinic_header(clinic: Clinic | None, subtitle: str = "", language: str = "es") -> str:
    """
    Return a unified header block (header-bar + logo + name + subtitle + contact + date).
    Compatible with all PDF generators in the system.
    """
    language = normalize_language(language)
    color = _clinic_primary_color(clinic)
    logo = _clinic_logo_src(clinic)
    cn = _clinic_name(clinic, language)
    gen = format_datetime(datetime.now(), language)
    contact_parts = _clinic_contact_parts(clinic, language)

    contact_html = ""
    if contact_parts:
        contact_html = f'<div class="contact-line">{"  ·  ".join(contact_parts)}</div>'

    subtitle_html = ""
    if subtitle:
        subtitle_html = f'<div class="header-subtitle">{escape(translate(subtitle, language))}</div>'

    return f"""<div class="header-bar" style="background:{color}"></div>
<div class="header">
    <img src="{logo}" class="header-logo" alt="Logo">
    <div class="header-text">
        <div class="header-title" style="color:{color}">{cn}</div>
        {subtitle_html}
    </div>
    <div class="header-date">{translate("Generado el", language)} {gen}</div>
</div>
{contact_html}"""


def render_pdf(inner_html: str, language: str = "es") -> bytes:
    from weasyprint import HTML

    language = normalize_language(language)
    css = SHARED_CSS.replace("Página", translate("Página", language))
    if language == "en":
        css = css.replace('" de "', '" of "')
    return HTML(string=f'<html lang="{language}"><head>{css}</head><body>{inner_html}</body></html>').write_pdf()


def money(v, language: str = "es") -> str:
    return format_currency(v or 0, language=language)
