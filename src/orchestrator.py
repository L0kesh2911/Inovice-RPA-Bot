import shutil
import time
import logging
import sys
from pathlib import Path

# Allow imports from src/ when running from project root
sys.path.insert(0, str(Path(__file__).parent))

from ocr_engine import extract_from_pdf
from parser import parse_invoice
from validator import validate_invoice
from database import check_duplicate, insert_invoice, log_step

# ── Logging setup ────────────────────────────────────────────
LOG_DIR = Path('logs')
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.FileHandler('logs/rpa_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ── Folder paths ─────────────────────────────────────────────
INBOX      = Path('data/inbox')
PROCESSED  = Path('data/processed')
EXCEPTIONS = Path('data/exceptions')

for folder in [INBOX, PROCESSED, EXCEPTIONS]:
    folder.mkdir(parents=True, exist_ok=True)


def process_invoice(pdf_path: Path) -> dict:
    """
    Full pipeline for a single invoice PDF.
    OCR -> Parse -> Validate -> Store -> Move file
    Returns a result dict.
    """
    start = time.perf_counter()
    result = {
        'file': pdf_path.name,
        'status': None,
        'invoice_number': None,
        'vendor': None,
        'total': None,
        'ocr_confidence': None,
        'errors': [],
        'processing_time': None
    }

    try:
        # ── Step 1: OCR ──────────────────────────────────────
        logger.info(f"[START] {pdf_path.name}")
        text, confidence = extract_from_pdf(str(pdf_path))
        result['ocr_confidence'] = confidence
        logger.info(f"[OCR]   Confidence: {confidence:.1f}%")

        # ── Step 2: Parse ────────────────────────────────────
        data = parse_invoice(text)
        result['invoice_number'] = data.invoice_number
        result['vendor']         = data.vendor_name
        result['total']          = data.total_amount
        logger.info(f"[PARSE] Invoice={data.invoice_number}, Vendor={data.vendor_name}, Total={data.total_amount}")

        # ── Step 3: Validate ─────────────────────────────────
        validation = validate_invoice(
            data=data,
            ocr_confidence=confidence,
            check_duplicate_fn=check_duplicate
        )

        # ── Step 4: Store in DB ──────────────────────────────
        elapsed = round(time.perf_counter() - start, 3)
        invoice_id = insert_invoice(data, validation, confidence, elapsed, pdf_path.name)
        log_step(invoice_id, 'complete', 'processed' if validation.is_valid else 'exception')

        # ── Step 5: Move file ────────────────────────────────
        if validation.is_valid:
            shutil.move(str(pdf_path), PROCESSED / pdf_path.name)
            result['status'] = 'processed'
            logger.info(f"[DONE]  {pdf_path.name} -> processed/ ({elapsed:.2f}s)")
        else:
            shutil.move(str(pdf_path), EXCEPTIONS / pdf_path.name)
            result['status'] = 'exception'
            result['errors'] = validation.errors
            logger.warning(f"[FAIL]  {pdf_path.name} -> exceptions/ | {validation.errors}")

    except Exception as e:
        result['status'] = 'error'
        result['errors'] = [str(e)]
        logger.error(f"[ERROR] {pdf_path.name}: {e}", exc_info=True)
        try:
            shutil.move(str(pdf_path), EXCEPTIONS / pdf_path.name)
        except Exception:
            pass

    result['processing_time'] = round(time.perf_counter() - start, 3)
    return result


def process_all_inbox() -> list:
    """Process every PDF currently sitting in inbox/."""
    pdfs = sorted(INBOX.glob('*.pdf'))
    if not pdfs:
        logger.info("No PDFs found in inbox/")
        return []

    logger.info(f"Found {len(pdfs)} invoices to process")
    results = []
    for pdf in pdfs:
        result = process_invoice(pdf)
        results.append(result)

    # ── Summary ──────────────────────────────────────────────
    passed  = sum(1 for r in results if r['status'] == 'processed')
    failed  = sum(1 for r in results if r['status'] in ('exception', 'error'))
    avg_sec = sum(r['processing_time'] for r in results) / len(results)

    logger.info("=" * 50)
    logger.info(f"BATCH COMPLETE: {len(results)} invoices")
    logger.info(f"  Passed:  {passed}")
    logger.info(f"  Failed:  {failed}")
    logger.info(f"  Avg time: {avg_sec:.2f}s/invoice")
    logger.info("=" * 50)

    return results


if __name__ == '__main__':
    results = process_all_inbox()

    print("\n" + "=" * 60)
    print(f"{'FILE':<35} {'STATUS':<12} {'CONFIDENCE':<12} {'TIME'}")
    print("=" * 60)
    for r in results:
        conf = f"{r['ocr_confidence']:.1f}%" if r['ocr_confidence'] else "N/A"
        print(f"{r['file']:<35} {r['status']:<12} {conf:<12} {r['processing_time']:.2f}s")
        if r['errors']:
            for err in r['errors']:
                print(f"  {'':35} -> {err}")
    print("=" * 60)