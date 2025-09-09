import csv
from pathlib import Path
from typing import List, Dict
from ..core.config import settings


def read_curation_csv(path: str | None = None) -> List[Dict[str, str]]:
    csv_path = Path(path or settings.curation_csv_path)
    if not csv_path.exists():
        return []
    with csv_path.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        rows = [dict(row) for row in reader]
    return rows



