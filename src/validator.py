import re
import json
from datetime import datetime, date
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = ['invoice_number', 'vendor_name', 'invoice_date', 'total_amount', 'subtotal', 'tax_amount']


@dataclass
class ValidationResult:
    is_valid: bool
    errors: list
    warnings: list


def load_approved_vendors(path: str = 'config/approved_vendors.json') -> set:
    with open(path) as f:
        vendors = json.load(f)
    return {v['vendor_name'].lower() for v in vendors}


def validate_invoice(data, ocr_confidence: float, check_duplicate_fn, vendor_path: str = 'config/approved_vendors.json') -> ValidationResult:
    errors = []
    warnings = []

    # 1. OCR confidence
    if ocr_confidence < 80:
        errors.append(f"OCR confidence too low: {ocr_confidence:.1f}% (minimum 80%)")

    # 2. Required fields
    for f in REQUIRED_FIELDS:
        if getattr(data, f) is None:
            errors.append(f"Missing required field: {f}")

    # Stop early if required fields are missing
    if errors:
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    # 3. Invoice number format
    if not re.match(r'^[A-Z0-9\-/]+$', data.invoice_number, re.IGNORECASE):
        errors.append(f"Invalid invoice number format: {data.invoice_number}")

    # 4. Duplicate check
    if check_duplicate_fn(data.invoice_number):
        errors.append(f"Duplicate invoice number: {data.invoice_number}")

    # 5. Date validation
    inv_date = None
    try:
        inv_date = datetime.strptime(data.invoice_date, '%Y-%m-%d').date()
        if inv_date > date.today():
            errors.append(f"Invoice date is in the future: {data.invoice_date}")
    except (ValueError, TypeError):
        errors.append(f"Unparseable invoice date: {data.invoice_date}")

    if data.due_date and inv_date:
        try:
            due = datetime.strptime(data.due_date, '%Y-%m-%d').date()
            if due < inv_date:
                errors.append(f"Due date {data.due_date} is before invoice date {data.invoice_date}")
        except ValueError:
            warnings.append(f"Could not parse due date: {data.due_date}")

    # 6. Amounts must be positive
    for amt_field in ['subtotal', 'tax_amount', 'total_amount']:
        val = getattr(data, amt_field)
        if val is not None and val <= 0:
            errors.append(f"{amt_field} must be > 0, got {val}")

    # 7. Math check: total = subtotal + tax
    if data.subtotal and data.tax_amount and data.total_amount:
        expected = round(data.subtotal + data.tax_amount, 2)
        if abs(expected - data.total_amount) > 0.01:
            errors.append(
                f"Total mismatch: {data.subtotal} + {data.tax_amount} = {expected}, "
                f"but invoice shows {data.total_amount}"
            )

    # 8. Vendor approval check
    try:
        approved = load_approved_vendors(vendor_path)
        if data.vendor_name.lower() not in approved:
            errors.append(f"Vendor not in approved list: {data.vendor_name}")
    except FileNotFoundError:
        warnings.append("approved_vendors.json not found — skipping vendor check")

    is_valid = len(errors) == 0
    logger.info(f"Validation {data.invoice_number}: {'PASS' if is_valid else 'FAIL'} — {errors}")
    return ValidationResult(is_valid=is_valid, errors=errors, warnings=warnings)