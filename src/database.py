import psycopg2
import os
from datetime import datetime
from dotenv import load_dotenv
import logging

load_dotenv()
logger = logging.getLogger(__name__)


def get_connection():
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=os.getenv('DB_PORT', '5432'),
        dbname=os.getenv('DB_NAME', 'invoice_rpa'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASSWORD', '')
    )


def check_duplicate(invoice_number: str) -> bool:
    """Return True if invoice number already exists in DB."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM invoices WHERE invoice_number = %s LIMIT 1",
                (invoice_number,)
            )
            return cur.fetchone() is not None


def insert_invoice(data, validation_result, ocr_confidence: float, processing_time: float, source_file: str) -> int:
    """Insert invoice record and return the new row id."""
    status = 'processed' if validation_result.is_valid else 'exception'
    error_details = '; '.join(validation_result.errors) if validation_result.errors else None

    sql = """
        INSERT INTO invoices (
            invoice_number, vendor_name, invoice_date, due_date,
            subtotal, tax_amount, total_amount, po_number,
            status, ocr_confidence, processing_time_seconds,
            error_details, source_file
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (invoice_number) DO UPDATE SET
            status = EXCLUDED.status,
            error_details = COALESCE(EXCLUDED.error_details, invoices.error_details) || '; DUPLICATE DETECTED',
            processed_at = NOW()
        RETURNING id
    """
    values = (
        data.invoice_number, data.vendor_name, data.invoice_date, data.due_date,
        data.subtotal, data.tax_amount, data.total_amount, data.po_number,
        status, ocr_confidence, processing_time, error_details, source_file
    )

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, values)
            invoice_id = cur.fetchone()[0]
            conn.commit()

    logger.info(f"Inserted invoice {data.invoice_number} (id={invoice_id}, status={status})")
    return invoice_id


def log_step(invoice_id: int, step: str, status: str, message: str = ''):
    """Log a processing step for an invoice."""
    sql = "INSERT INTO processing_log (invoice_id, step, status, message) VALUES (%s, %s, %s, %s)"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (invoice_id, step, status, message))
            conn.commit()


def get_daily_summary(target_date=None) -> dict:
    """Return summary stats for the given date (default: today)."""
    if target_date is None:
        target_date = datetime.today().date()

    sql = """
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN status = 'processed' THEN 1 ELSE 0 END) as passed,
            SUM(CASE WHEN status = 'exception' THEN 1 ELSE 0 END) as failed,
            SUM(CASE WHEN status = 'processed' THEN total_amount ELSE 0 END) as total_amount,
            AVG(processing_time_seconds) as avg_time
        FROM invoices
        WHERE DATE(processed_at) = %s
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (target_date,))
            row = cur.fetchone()
            return {
                'date': str(target_date),
                'total': row[0],
                'passed': row[1],
                'failed': row[2],
                'total_amount': float(row[3] or 0),
                'avg_time_sec': float(row[4] or 0)
            }


def get_recent_invoices(limit: int = 50) -> list:
    """Fetch most recent invoices for dashboard display."""
    sql = """
        SELECT invoice_number, vendor_name, invoice_date, total_amount,
               status, ocr_confidence, processing_time_seconds, error_details, processed_at
        FROM invoices
        ORDER BY processed_at DESC
        LIMIT %s
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            cols = [desc[0] for desc in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]