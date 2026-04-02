from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from pathlib import Path
import random
from datetime import datetime, timedelta

OUTPUT_DIR = Path('data/inbox')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VENDORS = [
    "Acme Corp LLC", "TechSupplies Inc", "Global Logistics Co",
    "Office Essentials Ltd", "DataSystems Inc", "CloudServices Corp",
    "PrintMedia LLC", "SecuritySolutions Inc"
]


def generate_invoice(
    output_path: str,
    inv_number: str,
    vendor: str,
    inv_date: datetime,
    subtotal: float,
    tax_rate: float = 0.08,
    corrupt_total: bool = False,
    missing_field: str = None
):
    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)
    if corrupt_total:
        total = round(total + random.uniform(5, 50), 2)

    due_date = inv_date + timedelta(days=30)
    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Header — vendor name
    story.append(Paragraph(f"<b>{vendor}</b>", styles['Title']))
    story.append(Paragraph("123 Business Ave, Suite 100, New York, NY 10001", styles['Normal']))
    story.append(Spacer(1, 0.2 * inch))

    # Invoice metadata
    if missing_field != 'invoice_number':
        story.append(Paragraph(f"Invoice No: {inv_number}", styles['Normal']))
    if missing_field != 'invoice_date':
        story.append(Paragraph(f"Invoice Date: {inv_date.strftime('%m/%d/%Y')}", styles['Normal']))
        story.append(Paragraph(f"Due Date: {due_date.strftime('%m/%d/%Y')}", styles['Normal']))

    story.append(Paragraph(f"PO Number: PO-{random.randint(5000, 9999)}", styles['Normal']))
    story.append(Spacer(1, 0.3 * inch))

    # Line items table
    items_data = [["Description", "Qty", "Unit Price", "Amount"]]
    num_items = random.randint(2, 5)
    for i in range(num_items):
        qty = random.randint(1, 20)
        price = round(random.uniform(10, 200), 2)
        items_data.append([
            f"Service Item {i + 1}",
            str(qty),
            f"${price:.2f}",
            f"${qty * price:.2f}"
        ])

    t = Table(items_data, colWidths=[3 * inch, 1 * inch, 1.5 * inch, 1.5 * inch])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.3 * inch))

    # Totals
    if missing_field != 'subtotal':
        story.append(Paragraph(f"Subtotal: ${subtotal:.2f}", styles['Normal']))
    story.append(Paragraph(f"Tax (8%): ${tax:.2f}", styles['Normal']))
    if missing_field != 'total_amount':
        story.append(Paragraph(f"<b>Total Amount Due: ${total:.2f}</b>", styles['Normal']))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("Payment Terms: Net 30", styles['Normal']))
    story.append(Paragraph("Thank you for your business!", styles['Italic']))

    doc.build(story)


def create_all_invoices():
    base_date = datetime(2024, 10, 1)
    invoice_counter = 1000
    cases = []

    # 20 clean invoices — all valid, should all pass
    for i in range(20):
        cases.append({
            'inv_number': f"INV-{invoice_counter + i}",
            'vendor': random.choice(VENDORS),
            'inv_date': base_date + timedelta(days=i),
            'subtotal': round(random.uniform(100, 5000), 2),
            'label': 'clean'
        })

    # 5 missing field invoices — should trigger exceptions
    missing_fields = ['invoice_number', 'invoice_date', 'subtotal', 'total_amount', 'invoice_number']
    for i, field in enumerate(missing_fields):
        cases.append({
            'inv_number': f"INV-{invoice_counter + 20 + i}",
            'vendor': random.choice(VENDORS),
            'inv_date': base_date + timedelta(days=20 + i),
            'subtotal': round(random.uniform(100, 2000), 2),
            'missing_field': field,
            'label': f'missing_{field}'
        })

    # 3 corrupt totals — subtotal + tax will not match total
    for i in range(3):
        cases.append({
            'inv_number': f"INV-{invoice_counter + 25 + i}",
            'vendor': random.choice(VENDORS),
            'inv_date': base_date + timedelta(days=25 + i),
            'subtotal': round(random.uniform(100, 2000), 2),
            'corrupt_total': True,
            'label': 'bad_math'
        })

    # 2 duplicate invoice numbers — same INV number as first two clean invoices
    for i in range(2):
        cases.append({
            'inv_number': f"INV-{invoice_counter + i}",  # intentional duplicate
            'vendor': random.choice(VENDORS),
            'inv_date': base_date + timedelta(days=28 + i),
            'subtotal': round(random.uniform(100, 2000), 2),
            'label': 'duplicate'
        })

    print(f"Generating {len(cases)} invoices...\n")

    for i, case in enumerate(cases):
        filename = f"invoice_{i + 1:03d}_{case['inv_number']}.pdf"
        output_path = str(OUTPUT_DIR / filename)

        generate_invoice(
            output_path=output_path,
            inv_number=case['inv_number'],
            vendor=case.get('vendor', random.choice(VENDORS)),
            inv_date=case['inv_date'],
            subtotal=case['subtotal'],
            corrupt_total=case.get('corrupt_total', False),
            missing_field=case.get('missing_field')
        )
        print(f"  [{case['label']:20s}] {filename}")

    print(f"\nDone. {len(cases)} invoices created in {OUTPUT_DIR}/")
    print("\nBreakdown:")
    print("  20 clean invoices       -> should all pass validation")
    print("   5 missing fields       -> should trigger exceptions")
    print("   3 corrupt totals       -> should trigger math validation errors")
    print("   2 duplicate numbers    -> should trigger duplicate detection")


if __name__ == '__main__':
    create_all_invoices()