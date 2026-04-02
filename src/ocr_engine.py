import pytesseract
from pdf2image import convert_from_path
from PIL import Image
import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)


def pdf_to_images(pdf_path: str, dpi: int = 300) -> list:
    """Convert PDF pages to PIL Images at target DPI."""
    try:
        images = convert_from_path(pdf_path, dpi=dpi)
        logger.info(f"Converted {pdf_path} to {len(images)} image(s)")
        return images
    except Exception as e:
        logger.error(f"PDF conversion failed for {pdf_path}: {e}")
        raise


def preprocess_image(pil_image: Image.Image) -> np.ndarray:
    """
    Improve OCR accuracy via preprocessing:
    1. Grayscale
    2. Upscale if small
    3. Adaptive thresholding
    4. Noise removal
    """
    img = np.array(pil_image)

    # Convert to grayscale
    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    else:
        gray = img

    # Upscale if resolution is low
    h, w = gray.shape
    if w < 1800:
        scale = 1800 / w
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # Adaptive threshold — handles uneven lighting in scanned docs
    binary = cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2
    )

    # Remove small noise
    kernel = np.ones((1, 1), np.uint8)
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

    return cleaned


def extract_text(pil_image: Image.Image, preprocess: bool = True) -> tuple:
    """
    Extract text from image.
    Returns (text, avg_confidence).
    """
    config = r'--oem 3 --psm 6'

    if preprocess:
        img_array = preprocess_image(pil_image)
        img = Image.fromarray(img_array)
    else:
        img = pil_image

    # Get confidence data
    data = pytesseract.image_to_data(img, config=config, output_type=pytesseract.Output.DICT)

    confidences = [
        int(c) for c, txt in zip(data['conf'], data['text'])
        if int(c) > 0 and txt.strip()
    ]

    avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    full_text = pytesseract.image_to_string(img, config=config)

    logger.debug(f"OCR confidence: {avg_confidence:.1f}%")
    return full_text, round(avg_confidence, 2)


def extract_from_pdf(pdf_path: str) -> tuple:
    """Full pipeline: PDF -> images -> OCR -> (text, confidence)."""
    images = pdf_to_images(pdf_path)

    all_text = []
    all_confidences = []

    for page_num, image in enumerate(images, 1):
        text, confidence = extract_text(image)
        all_text.append(text)
        all_confidences.append(confidence)
        logger.info(f"Page {page_num}: {confidence:.1f}% confidence")

    combined_text = "\n".join(all_text)
    avg_confidence = sum(all_confidences) / len(all_confidences)

    return combined_text, round(avg_confidence, 2)