import time
import sys
import logging
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

sys.path.insert(0, str(Path(__file__).parent))
from orchestrator import process_invoice

logger = logging.getLogger(__name__)

INBOX = Path('data/inbox')


class InvoiceHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)
        if path.suffix.lower() != '.pdf':
            return

        # Wait 1 second to ensure file write is complete
        time.sleep(1)
        logger.info(f"New file detected: {path.name}")

        result = process_invoice(path)

        # Print summary to terminal
        print("\n" + "=" * 50)
        print(f"File    : {result['file']}")
        print(f"Status  : {result['status'].upper()}")
        print(f"Invoice : {result['invoice_number']}")
        print(f"Vendor  : {result['vendor']}")
        print(f"Total   : ${result['total'] or 0:,.2f}")
        print(f"OCR     : {result['ocr_confidence']:.1f}%")
        print(f"Time    : {result['processing_time']:.2f}s")
        if result['errors']:
            print("Errors  :")
            for e in result['errors']:
                print(f"  -> {e}")
        print("=" * 50 + "\n")


def start_monitor(inbox_path: str = 'data/inbox'):
    INBOX.mkdir(parents=True, exist_ok=True)

    handler = InvoiceHandler()
    observer = Observer()
    observer.schedule(handler, inbox_path, recursive=False)
    observer.start()

    print("=" * 50)
    print("  Invoice RPA Bot — Live Monitor")
    print(f"  Watching: {inbox_path}/")
    print("  Drop any invoice PDF to process automatically")
    print("  Press Ctrl+C to stop")
    print("=" * 50 + "\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("Monitor stopped by user")
        print("\nBot stopped.")

    observer.join()


if __name__ == '__main__':
    start_monitor()