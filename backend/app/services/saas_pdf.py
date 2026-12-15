"""PDF of the invoices WE issue to clinics (invoice, receipt when paid, credit note)."""
import json
from html import escape

from app.core.config import get_settings
from app.core.localization import format_currency, format_date, normalize_language, translate
from app.models.plan import Invoice
from app.services.pdfs import render_pdf


def saas_invoice_pdf(inv: Invoice, language: str = "es") -> bytes:
    language = normalize_language(language)
    seller = json.loads(inv.seller_info or "{}")
    buyer = json.loads(inv.buyer_info or "{}")
    kind = translate("ABONO" if inv.kind == "credit_note" else ("RECIBO / FACTURA" if inv.status == "paid" else "FACTURA"), language)
    lines = json.loads(inv.lines or "[]")

    def party(p):
        return "<br/>".join(escape(str(x)) for x in (p.get("company_name"), f"{translate('CIF', language)}: {p['vat_name']}" if p.get("vat_name") else None,
                                                     p.get("address"), " ".join(filter(None, [p.get("zip_code"), p.get("city")])),
                                                     p.get("email")) if x)

    rows = "".join(
        f"<tr><td>{escape(l['concept'])}</td><td class='r'>{l['qty']}</td><td class='r'>{format_currency(l['unit'], language=language)}</td><td class='r'>{format_currency(l['amount'], language=language)}</td></tr>"
        for l in lines)
    inner = f"""<div class="section-title" style="color:#1e40af">{kind}</div>
    <style>.section-title::after{{background:#1e40af}}</style>
    <div class="muted" style="margin-bottom:12px">Nº {escape(inv.name or '')} · {format_date(inv.billing_date, language)} · {translate('Periodo', language)} {inv.month}</div>
    <table style="margin-top:14px"><tr><td style="width:50%"><b>{translate('Emisor', language)}</b><br/>{party(seller)}</td><td><b>{translate('Cliente', language)}</b><br/>{party(buyer)}</td></tr></table>
    <table style="margin-top:18px"><tr><th>{translate('Concepto', language)}</th><th class="r">{translate('Cant.', language)}</th><th class="r">{translate('Precio', language)}</th><th class="r">{translate('Importe', language)}</th></tr>{rows}</table>
    <table class="tot" style="margin-top:12px;width:280px;margin-left:auto">
    <tr><td>{translate('Base imponible', language)}</td><td class="r">{format_currency(inv.net_total, language=language)}</td></tr>
    <tr><td>IVA ({float(inv.vat_rate or 0):g}%)</td><td class="r">{format_currency(inv.vat_total, language=language)}</td></tr>
    <tr><td>{translate('Total', language)}</td><td class="r">{format_currency(inv.total_amount, language=language)}</td></tr></table>
    <p class="muted" style="margin-top:20px">{(translate('Pagada el', language) + ' ' + format_date(inv.paid_at, language) + ' ' + translate('con tarjeta.', language)) if inv.status == 'paid' and inv.paid_at else translate('Pago con tarjeta. Vencimiento:', language) + ' ' + (format_date(inv.due_date, language) if inv.due_date else '')}</p>
    <div class="footer-note">{translate('Documento generado por', language)} {get_settings().APP_BRAND_NAME} — {format_date(inv.billing_date, language)}</div>"""
    return render_pdf(inner, language=language)
