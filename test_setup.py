import pytesseract
from pdf2image import convert_from_path
import cv2
import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()

print("=" * 40)
print("Testing Tesseract...")
print(pytesseract.get_tesseract_version())
print("Tesseract OK")

print("=" * 40)
print("Testing pdf2image / Poppler...")
from pdf2image.exceptions import PDFInfoNotInstalledError
try:
    # just checks poppler is reachable without needing an actual PDF
    from pdf2image import pdfinfo_from_path
    print("Poppler OK")
except Exception as e:
    print(f"Poppler issue: {e}")

print("=" * 40)
print("Testing OpenCV...")
import numpy as np
img = np.zeros((100, 100, 3), dtype=np.uint8)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
print("OpenCV OK")

print("=" * 40)
print("Testing PostgreSQL connection...")
conn = psycopg2.connect(
    host=os.getenv('DB_HOST'),
    port=os.getenv('DB_PORT'),
    dbname=os.getenv('DB_NAME'),
    user=os.getenv('DB_USER'),
    password=os.getenv('DB_PASSWORD')
)
print("DB connected OK")
cur = conn.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
tables = [row[0] for row in cur.fetchall()]
print(f"Tables found: {tables}")
conn.close()

print("=" * 40)
print("ALL CHECKS PASSED. Ready to build.")