"""HTML -> PDF documents with the clinic's logo and fiscal header."""
import base64
from html import escape

from app.models.clinic import Clinic

CSS = """
<style>
 body{font-family:Helvetica,Arial,sans-serif;font-size:10.5pt;color:#0f172a}
 h1{font-size:18pt;margin:0} h2{font-size:12pt;margin:18px 0 6px}
 .muted{color:#64748b;font-size:9pt} table{width:100%;border-collapse:collapse}
 th{background:#f1f5f9;text-align:left;padding:6px;font-size:9pt} td{padding:6px;border-bottom:1px solid #e2e8f0}
 .r{text-align:right} .box{background:#f8fafc;border-radius:6px;padding:10px;margin-top:14px}
 .tot td{border:0;font-weight:bold} .head{display:flex;justify-content:space-between}
</style>
"""


def logo_img(clinic: Clinic | None, height: int = 48) -> str:
    if clinic and clinic.logo_data:
        b64 = base64.b64encode(clinic.logo_data).decode()
        return f'<img src="data:{clinic.logo_mime or "image/png"};base64,{b64}" style="max-height:{height}px;max-width:180px"/>'
    return ""


def clinic_header(clinic: Clinic | None) -> str:
    if not clinic:
        return ""
    lines = [clinic.legal_name or clinic.name]
    if clinic.tax_id:
        lines.append(f"CIF/NIF: {clinic.tax_id}")
    if clinic.address:
        lines.append(clinic.address)
    contact = " · ".join(x for x in (clinic.phone, clinic.email) if x)
    if contact:
        lines.append(contact)
    body = "<br/>".join(escape(l) for l in lines)
    return f'<div class="head"><div>{logo_img(clinic)}<div class="muted" style="margin-top:6px">{body}</div></div></div>'


def render_pdf(inner_html: str) -> bytes:
    from weasyprint import HTML

    return HTML(string=f"<html><head>{CSS}</head><body>{inner_html}</body></html>").write_pdf()


def money(v) -> str:
    return f"{float(v or 0):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
