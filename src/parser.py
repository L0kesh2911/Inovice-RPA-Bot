import re
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class InvoiceData:
    invoice_number: Optional[str] = None
    vendor_name: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    po_number: Optional[str] = None
    raw_text: str = ""
    parse_warnings: list = field(default_factory=list)


def _find_first(patterns: list, text: str, group: int = 1) -> Optional[str]:
    """Try multiple regex patterns, return first match."""
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            try:
                return m.group(group).strip()
            except IndexError:
                continue
    return None


def _parse_amount(raw: Optional[str]) -> Optional[float]:
    """Convert '$1,234.56' or '1234.56' to float."""
    if not raw:
        return None
    cleaned = re.sub(r'[^\d.]', '', raw)
    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def _parse_date(raw: Optional[str]) -> Optional[str]:
    """Normalize various date formats to YYYY-MM-DD."""
    if not raw:
        return None
    formats = [
        '%m/%d/%Y', '%m-%d-%Y', '%d/%m/%Y',
        '%B %d, %Y', '%b %d, %Y', '%Y-%m-%d'
    ]
    for fmt in formats:
        try:
            return datetime.strptime(raw.strip(), fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    return raw  # Return raw if unparseable — validator will flag it


def parse_invoice(text: str) -> InvoiceData:
    """Extract invoice fields from OCR text using regex."""
    data = InvoiceData(raw_text=text)

    # Invoice Number
    data.invoice_number = _find_first([
        r'Invoice\s*(?:No|Number|#|Num)\.?\s*[:\-]?\s*([A-Z0-9\-/]+)',
        r'INV[\-#]?\s*([A-Z0-9\-]+)',
        r'#\s*([A-Z0-9\-]{4,15})',
    ], text)

    # Vendor Name
    vendor_raw = _find_first([
        r'(?:From|Vendor|Supplier|Billed?\s*By)[:\s]+([A-Za-z0-9\s&,\.]+?)(?:\n|Ltd|LLC|Inc|Corp)',
        r'^([A-Z][A-Za-z\s&]+(?:Ltd|LLC|Inc|Corp|Co)\.?)',
    ], text)
    if vendor_raw:
        data.vendor_name = re.sub(r'\s+', ' ', vendor_raw).strip()

    # Invoice Date
    invoice_date_raw = _find_first([
        r'Invoice\s*Date[:\s]+(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
        r'Date\s*(?:of\s*Invoice)?[:\s]+(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
        r'(?:Issued|Dated?)[:\s]+(\w+ \d{1,2},?\s*\d{4})',
    ], text)
    data.invoice_date = _parse_date(invoice_date_raw)

    # Due Date
    due_date_raw = _find_first([
        r'(?:Due|Payment\s*Due)\s*Date[:\s]+(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
        r'Due\s*By[:\s]+(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})',
    ], text)
    data.due_date = _parse_date(due_date_raw)

    # Subtotal
    subtotal_raw = _find_first([
        r'Subtotal[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
        r'Sub\s*Total[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
    ], text)
    data.subtotal = _parse_amount(subtotal_raw)

    # Tax
    tax_raw = _find_first([
        r'Tax\s*\([^)]*\)\s*[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
        r'(?:Tax|GST|VAT|HST)\s*[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
        r'(?:Sales\s*Tax)\s*[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
    ], text)
    data.tax_amount = _parse_amount(tax_raw)

    # Total
    total_raw = _find_first([
        r'(?:Total\s*Amount\s*Due|Grand\s*Total|Total\s*Due|Amount\s*Due)[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
        r'TOTAL[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
        r'Total[:\s]+\$?\s*([\d,]+\.?\d{0,2})',
    ], text)
    data.total_amount = _parse_amount(total_raw)

    # PO Number (optional)
    data.po_number = _find_first([
        r'PO\s*(?:Number|No|#)[:\s]+([A-Z0-9\-]+)',
        r'Purchase\s*Order[:\s]+([A-Z0-9\-]+)',
    ], text)

    logger.info(f"Parsed: invoice={data.invoice_number}, vendor={data.vendor_name}, total={data.total_amount}")
    return data