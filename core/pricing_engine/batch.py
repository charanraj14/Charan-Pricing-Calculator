from pathlib import Path
from typing import List, Dict, Any
from .engine import PricingEngine


def scan_month_folder(month_folder: str, engine: PricingEngine) -> List[Dict[str, Any]]:
    """
    Expected structure:

        Month/
            Customer A/
                10 CARD WT LAM.pdf
                7 CARD F&B WT CUT.jpg
            Customer B/
                15 CARD F&B WT CUT.pdf

    The filename (without extension) is treated as the pricing/job description.
    Each immediate child folder is treated as the customer/name.
    Files inside those folders are processed individually.
    """
    root = Path(month_folder)
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Invalid month folder: {month_folder}")

    results = []

    for customer_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        customer = customer_dir.name

        for file_path in sorted(p for p in customer_dir.iterdir() if p.is_file()):
            # Use filename without extension as the pricing text.
            job_text = file_path.stem.strip()
            calculation = engine.calculate(job_text)

            results.append({
                "customer": customer,
                "file_name": file_path.name,
                "file_path": str(file_path),
                "job_text": job_text,
                "calculation": calculation,
            })

    return results
