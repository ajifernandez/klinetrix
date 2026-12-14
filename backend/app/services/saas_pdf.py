"""PDF of the invoices WE issue to clinics (invoice, receipt when paid, credit note)."""
import json
from html import escape

from app.core.config import get_settings
from app.models.plan import Invoice
from app.services.pdfs import money, render_pdf


def saas_invoice_pdf(inv: Invoice) -> bytes:
    seller = json.loads(inv.seller_info or "{}")
    buyer = json.loads(inv.buyer_info or "{}")
    kind = "ABONO" if inv.kind == "credit_note" else ("RECIBO / FACTURA" if inv.status == "paid" else "FACTURA")
    lines = json.loads(inv.lines or "[]")

    def party(p):
        return "<br/>".join(escape(str(x)) for x in (p.get("company_name"), f"CIF: {p['vat_name']}" if p.get("vat_name") else None,
                                                     p.get("address"), " ".join(filter(None, [p.get("zip_code"), p.get("city")])),
                                                     p.get("email")) if x)

    rows = "".join(
        f"<tr><td>{escape(l['concept'])}</td><td class='r'>{l['qty']}</td><td class='r'>{money(l['unit'])}</td><td class='r'>{money(l['amount'])}</td></tr>"
        for l in lines)
    inner = f"""<div class="section-title" style="color:#1e40af">{kind}</div>
    <style>.section-title::after{{background:#1e40af}}</style>
    <div class="muted" style="margin-bottom:12px">Nº {escape(inv.name or '')} · {inv.billing_date:%d/%m/%Y} · Periodo {inv.month}</div>
    <table style="margin-top:14px"><tr><td style="width:50%"><b>Emisor</b><br/>{party(seller)}</td><td><b>Cliente</b><br/>{party(buyer)}</td></tr></table>
    <table style="margin-top:18px"><tr><th>Concepto</th><th class="r">Cant.</th><th class="r">Precio</th><th class="r">Importe</th></tr>{rows}</table>
    <table class="tot" style="margin-top:12px;width:280px;margin-left:auto">
    <tr><td>Base imponible</td><td class="r">{money(inv.net_total)}</td></tr>
    <tr><td>IVA ({float(inv.vat_rate or 0):g}%)</td><td class="r">{money(inv.vat_total)}</td></tr>
    <tr><td>Total</td><td class="r">{money(inv.total_amount)}</td></tr></table>
    <p class="muted" style="margin-top:20px">{'Pagada el ' + inv.paid_at.strftime('%d/%m/%Y') + ' con tarjeta.' if inv.status == 'paid' and inv.paid_at else 'Pago con tarjeta. Vencimiento: ' + (inv.due_date.strftime('%d/%m/%Y') if inv.due_date else '')}</p>
    <div class="footer-note">Documento generado por {get_settings().APP_BRAND_NAME} — {inv.billing_date:%d/%m/%Y}</div>"""
    return render_pdf(inner)
