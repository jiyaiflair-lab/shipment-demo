"""Server-side PDF generation for Purchase Orders and AP Invoices using ReportLab."""

from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BRAND_DARK = colors.HexColor("#0F172A")
BRAND_INDIGO = colors.HexColor("#4338CA")
BRAND_INDIGO_BG = colors.HexColor("#EEF2FF")
SLATE_600 = colors.HexColor("#475569")
SLATE_400 = colors.HexColor("#94A3B8")
SLATE_200 = colors.HexColor("#E2E8F0")
SLATE_50 = colors.HexColor("#F8FAFC")
EMERALD_700 = colors.HexColor("#047857")
EMERALD_BG = colors.HexColor("#ECFDF5")
AMBER_700 = colors.HexColor("#B45309")
AMBER_BG = colors.HexColor("#FFFBEB")
ROSE_700 = colors.HexColor("#BE123C")
ROSE_BG = colors.HexColor("#FFF1F2")


def _fmt_money(val: float) -> str:
    return f"${float(val or 0):,.2f}"


def _status_colors(status: str) -> tuple[colors.Color, colors.Color]:
    s = (status or "").lower()
    if s in ("paid", "received"):
        return EMERALD_700, EMERALD_BG
    if s in ("overdue", "cancelled", "void"):
        return ROSE_700, ROSE_BG
    if s in ("draft", "drafted", "partially paid", "partially received"):
        return AMBER_700, AMBER_BG
    return BRAND_INDIGO, BRAND_INDIGO_BG


def _base_styles():
    styles = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "brand",
            parent=styles["Heading1"],
            fontSize=17,
            textColor=BRAND_DARK,
            leading=20,
            spaceAfter=2,
        ),
        "sub": ParagraphStyle(
            "sub",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=SLATE_600,
            leading=11,
        ),
        "label": ParagraphStyle(
            "label",
            parent=styles["Normal"],
            fontSize=7.2,
            textColor=SLATE_400,
            leading=9,
            spaceAfter=2,
        ),
        "value": ParagraphStyle(
            "value",
            parent=styles["Normal"],
            fontSize=9,
            textColor=BRAND_DARK,
            leading=12,
        ),
        "value_bold": ParagraphStyle(
            "value_bold",
            parent=styles["Normal"],
            fontSize=9.2,
            fontName="Helvetica-Bold",
            textColor=BRAND_DARK,
            leading=12,
        ),
        "th": ParagraphStyle(
            "th",
            parent=styles["Normal"],
            fontSize=7.5,
            fontName="Helvetica-Bold",
            textColor=SLATE_600,
        ),
        "th_r": ParagraphStyle(
            "th_r",
            parent=styles["Normal"],
            fontSize=7.5,
            fontName="Helvetica-Bold",
            textColor=SLATE_600,
            alignment=2,
        ),
        "td": ParagraphStyle(
            "td",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=BRAND_DARK,
            leading=11,
        ),
        "td_r": ParagraphStyle(
            "td_r",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=BRAND_DARK,
            leading=11,
            alignment=2,
        ),
        "note": ParagraphStyle(
            "note",
            parent=styles["Normal"],
            fontSize=8,
            textColor=SLATE_600,
            leading=11,
        ),
    }


def _header_block(doc_type: str, doc_number: str, status: str, st: dict[str, ParagraphStyle]) -> Table:
    fg, bg = _status_colors(status)
    badge = Table(
        [[Paragraph(f"<font color='{fg.hexval()}'><b>{status.upper()}</b></font>", ParagraphStyle("b", fontSize=8, alignment=1))]],
        colWidths=[1.45 * inch],
    )
    badge.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.6, fg),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    left = [
        Paragraph(f"{doc_type} · {doc_number}", st["brand"]),
        Paragraph("Meridian Tower US Retail Supply Chain Operations", st["sub"]),
    ]
    tbl = Table([[left, badge]], colWidths=[5.4 * inch, 1.6 * inch])
    tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return tbl


def generate_po_pdf(po_data: dict[str, Any]) -> bytes:
    """Render a print-ready Purchase Order PDF and return raw bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{po_data['poNumber']} - Meridian Tower",
    )
    st = _base_styles()
    story: list[Any] = []

    story.append(_header_block("Purchase Order", po_data["poNumber"], po_data["status"], st))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.8, color=SLATE_200))
    story.append(Spacer(1, 14))

    meta_rows = [
        [
            [Paragraph("SUPPLIER", st["label"]), Paragraph(po_data["supplier"], st["value_bold"])],
            [Paragraph("DELIVER TO WAREHOUSE", st["label"]), Paragraph(po_data["warehouse"], st["value_bold"])],
        ],
        [
            [Paragraph("CREATED / TERMS", st["label"]), Paragraph(f"{po_data.get('createdAt') or 'Today'} · {po_data.get('paymentTerms') or 'Net 30'}", st["value"])],
            [Paragraph("EXPECTED DELIVERY", st["label"]), Paragraph(po_data.get("expectedDelivery") or "TBD", st["value"])],
        ],
        [
            [Paragraph("AUTHORIZED BY", st["label"]), Paragraph(po_data.get("createdBy") or "Meridian Operator", st["value"])],
            [Paragraph("CURRENCY", st["label"]), Paragraph("USD ($)", st["value"])],
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[3.5 * inch, 3.5 * inch])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 8))

    # Line items table
    rows = [
        [
            Paragraph("SKU", st["th"]),
            Paragraph("DESCRIPTION", st["th"]),
            Paragraph("ORDERED", st["th_r"]),
            Paragraph("RECEIVED", st["th_r"]),
            Paragraph("UNIT PRICE", st["th_r"]),
            Paragraph("LINE TOTAL", st["th_r"]),
        ]
    ]
    for it in po_data.get("items") or []:
        rows.append(
            [
                Paragraph(f"<b>{it['sku']}</b>", st["td"]),
                Paragraph(str(it.get("description") or it["sku"]), st["td"]),
                Paragraph(f"{int(it['orderedQty']):,}", st["td_r"]),
                Paragraph(f"{int(it.get('receivedQty') or 0):,}", st["td_r"]),
                Paragraph(_fmt_money(it["unitPrice"]), st["td_r"]),
                Paragraph(f"<b>{_fmt_money(it['lineTotal'])}</b>", st["td_r"]),
            ]
        )

    item_tbl = Table(
        rows,
        colWidths=[0.95 * inch, 2.55 * inch, 0.8 * inch, 0.8 * inch, 0.95 * inch, 0.95 * inch],
        repeatRows=1,
    )
    item_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SLATE_50),
                ("LINEABOVE", (0, 0), (-1, 0), 0.75, SLATE_200),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, SLATE_200),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, SLATE_200),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(item_tbl)
    story.append(Spacer(1, 14))

    subtotal = float(po_data.get("subtotal") or po_data.get("totalEur") or 0)
    tax = float(po_data.get("taxAmount") or 0)
    shipping = float(po_data.get("shippingCost") or 0)
    total = float(po_data.get("totalEur") or (subtotal + tax + shipping))

    totals_rows = [
        ["", Paragraph("Subtotal", st["td_r"]), Paragraph(_fmt_money(subtotal), st["td_r"])],
        ["", Paragraph("Tax", st["td_r"]), Paragraph(_fmt_money(tax), st["td_r"])],
        ["", Paragraph("Shipping / Freight", st["td_r"]), Paragraph(_fmt_money(shipping), st["td_r"])],
        [
            "",
            Paragraph("<font size='10'><b>Total PO Value</b></font>", st["td_r"]),
            Paragraph(f"<font size='10' color='{BRAND_INDIGO.hexval()}'><b>{_fmt_money(total)}</b></font>", st["td_r"]),
        ],
    ]
    totals_tbl = Table(totals_rows, colWidths=[4.2 * inch, 1.6 * inch, 1.2 * inch])
    totals_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (1, 3), (2, 3), 1.0, BRAND_DARK),
                ("BACKGROUND", (1, 3), (2, 3), BRAND_INDIGO_BG),
                ("TOPPADDING", (1, 0), (2, -1), 5),
                ("BOTTOMPADDING", (1, 0), (2, -1), 5),
                ("RIGHTPADDING", (1, 0), (2, -1), 6),
            ]
        )
    )
    story.append(totals_tbl)

    if po_data.get("notes"):
        story.append(Spacer(1, 18))
        story.append(Paragraph("NOTES / DELIVERY INSTRUCTIONS", st["label"]))
        story.append(Paragraph(str(po_data["notes"]), st["note"]))

    story.append(Spacer(1, 26))
    story.append(HRFlowable(width="100%", thickness=0.5, color=SLATE_200))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "Generated by Meridian Tower Control · Accounts Payable &amp; Procurement · USD ($)",
            st["label"],
        )
    )

    doc.build(story)
    return buf.getvalue()


def generate_invoice_pdf(inv_data: dict[str, Any]) -> bytes:
    """Render a print-ready AP Supplier Invoice PDF and return raw bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{inv_data['invoiceNumber']} - Meridian Tower AP Invoice",
    )
    st = _base_styles()
    story: list[Any] = []

    display_status = "Overdue" if inv_data.get("isOverdue") else inv_data["status"]
    story.append(_header_block("AP Invoice", inv_data["invoiceNumber"], display_status, st))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.8, color=SLATE_200))
    story.append(Spacer(1, 14))

    ref_parts = []
    if inv_data.get("vendorInvoiceRef"):
        ref_parts.append(f"Vendor Bill #{inv_data['vendorInvoiceRef']}")
    if inv_data.get("poNumber"):
        ref_parts.append(f"PO: {inv_data['poNumber']}")
    if inv_data.get("shipmentId"):
        ref_parts.append(f"Shipment: {inv_data['shipmentId']}")
    ref_line = " · ".join(ref_parts) if ref_parts else "Manual Entry"

    meta_rows = [
        [
            [Paragraph("VENDOR (PAYABLE TO)", st["label"]), Paragraph(inv_data["vendor"], st["value_bold"])],
            [Paragraph("BILL TO / WAREHOUSE", st["label"]), Paragraph(f"Meridian Tower — {inv_data['warehouse']}", st["value_bold"])],
        ],
        [
            [Paragraph("ISSUE DATE / DUE DATE", st["label"]), Paragraph(f"{inv_data['issueDate']}  →  <b>{inv_data['dueDate']}</b>", st["value"])],
            [Paragraph("PAYMENT TERMS", st["label"]), Paragraph(inv_data.get("paymentTerms") or "Net 30", st["value"])],
        ],
        [
            [Paragraph("REFERENCES", st["label"]), Paragraph(ref_line, st["value"])],
            [Paragraph("PREPARED BY", st["label"]), Paragraph(inv_data.get("createdBy") or "Meridian AP Team", st["value"])],
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[3.5 * inch, 3.5 * inch])
    meta_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 8))

    # Line items
    rows = [
        [
            Paragraph("SKU", st["th"]),
            Paragraph("DESCRIPTION", st["th"]),
            Paragraph("QTY", st["th_r"]),
            Paragraph("UNIT PRICE", st["th_r"]),
            Paragraph("LINE TOTAL", st["th_r"]),
        ]
    ]
    for it in inv_data.get("items") or []:
        rows.append(
            [
                Paragraph(str(it.get("sku") or "—"), st["td"]),
                Paragraph(str(it.get("description") or "Line Item"), st["td"]),
                Paragraph(f"{int(it['quantity']):,}", st["td_r"]),
                Paragraph(_fmt_money(it["unitPrice"]), st["td_r"]),
                Paragraph(f"<b>{_fmt_money(it['lineTotal'])}</b>", st["td_r"]),
            ]
        )

    item_tbl = Table(
        rows,
        colWidths=[0.95 * inch, 3.25 * inch, 0.7 * inch, 1.0 * inch, 1.1 * inch],
        repeatRows=1,
    )
    item_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), SLATE_50),
                ("LINEABOVE", (0, 0), (-1, 0), 0.75, SLATE_200),
                ("LINEBELOW", (0, 0), (-1, 0), 0.75, SLATE_200),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, SLATE_200),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(item_tbl)
    story.append(Spacer(1, 14))

    totals_rows = [
        ["", Paragraph("Subtotal", st["td_r"]), Paragraph(_fmt_money(inv_data["subtotal"]), st["td_r"])],
        [
            "",
            Paragraph(f"Tax ({float(inv_data.get('taxRate') or 0):.1f}%)", st["td_r"]),
            Paragraph(_fmt_money(inv_data.get("taxAmount") or 0), st["td_r"]),
        ],
        ["", Paragraph("Freight / Handling", st["td_r"]), Paragraph(_fmt_money(inv_data.get("freightCost") or 0), st["td_r"])],
    ]
    if float(inv_data.get("discount") or 0) > 0:
        totals_rows.append(
            ["", Paragraph("Discount", st["td_r"]), Paragraph(f"-{_fmt_money(inv_data['discount'])}", st["td_r"])]
        )
    totals_rows.extend(
        [
            [
                "",
                Paragraph("<b>Invoice Total</b>", st["td_r"]),
                Paragraph(f"<b>{_fmt_money(inv_data['totalAmount'])}</b>", st["td_r"]),
            ],
            [
                "",
                Paragraph("Amount Paid", st["td_r"]),
                Paragraph(f"<font color='{EMERALD_700.hexval()}'>-{_fmt_money(inv_data.get('amountPaid') or 0)}</font>", st["td_r"]),
            ],
            [
                "",
                Paragraph("<font size='10'><b>Balance Due</b></font>", st["td_r"]),
                Paragraph(
                    f"<font size='10' color='{BRAND_INDIGO.hexval()}'><b>{_fmt_money(inv_data.get('balanceDue') or 0)}</b></font>",
                    st["td_r"],
                ),
            ],
        ]
    )

    total_idx = len(totals_rows) - 3
    due_idx = len(totals_rows) - 1
    totals_tbl = Table(totals_rows, colWidths=[4.0 * inch, 1.8 * inch, 1.2 * inch])
    totals_tbl.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (1, total_idx), (2, total_idx), 0.75, SLATE_200),
                ("LINEABOVE", (1, due_idx), (2, due_idx), 1.0, BRAND_DARK),
                ("BACKGROUND", (1, due_idx), (2, due_idx), BRAND_INDIGO_BG),
                ("TOPPADDING", (1, 0), (2, -1), 4.5),
                ("BOTTOMPADDING", (1, 0), (2, -1), 4.5),
                ("RIGHTPADDING", (1, 0), (2, -1), 6),
            ]
        )
    )
    story.append(totals_tbl)

    # Payment history section
    payments = inv_data.get("payments") or []
    if payments:
        story.append(Spacer(1, 18))
        story.append(Paragraph("PAYMENT HISTORY", st["label"]))
        p_rows = [
            [
                Paragraph("DATE", st["th"]),
                Paragraph("METHOD", st["th"]),
                Paragraph("REFERENCE", st["th"]),
                Paragraph("RECORDED BY", st["th"]),
                Paragraph("AMOUNT", st["th_r"]),
            ]
        ]
        for p in payments:
            p_rows.append(
                [
                    Paragraph(str(p.get("paidAt") or ""), st["td"]),
                    Paragraph(str(p.get("method") or "ACH"), st["td"]),
                    Paragraph(str(p.get("reference") or "—"), st["td"]),
                    Paragraph(str(p.get("recordedBy") or "—"), st["td"]),
                    Paragraph(f"<b>{_fmt_money(p['amount'])}</b>", st["td_r"]),
                ]
            )
        p_tbl = Table(p_rows, colWidths=[1.1 * inch, 0.9 * inch, 2.0 * inch, 1.8 * inch, 1.2 * inch])
        p_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE_50),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, SLATE_200),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.4, SLATE_200),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(p_tbl)

    if inv_data.get("notes"):
        story.append(Spacer(1, 16))
        story.append(Paragraph("NOTES", st["label"]))
        story.append(Paragraph(str(inv_data["notes"]), st["note"]))

    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", thickness=0.5, color=SLATE_200))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "Generated by Meridian Tower Control · Accounts Payable (AP) · USD ($)",
            st["label"],
        )
    )

    doc.build(story)
    return buf.getvalue()
