"""Generate realistic Incoming Quality Control (IQC) and delivery data."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CSV_PATH = DATA_DIR / "iqc_inspections.csv"

DEFECT_TYPES = [
    "Dimensional Out-of-Spec",
    "Surface Finish / Burr",
    "Material Hardness",
    "Thread / Fitment",
    "Packaging Damage",
    "Missing Documentation",
]


@dataclass(frozen=True)
class SupplierProfile:
    supplier_id: str
    supplier_name: str
    commodity: str
    region: str
    defect_rate: float
    on_time_prob: float
    avg_lot_qty: int


SUPPLIERS: list[SupplierProfile] = [
    SupplierProfile("SUP-001", "Bajio Precision CNC", "Machined Parts", "Guanajuato", 0.0008, 0.97, 1200),
    SupplierProfile("SUP-002", "AceroFlex Stampings", "Stampings", "Querétaro", 0.0022, 0.94, 2500),
    SupplierProfile("SUP-003", "Nippon Fasteners MX", "Fasteners", "Aguascalientes", 0.0005, 0.98, 5000),
    SupplierProfile("SUP-004", "Polímeros del Centro", "Polymers", "Guanajuato", 0.0055, 0.86, 1800),
    SupplierProfile("SUP-005", "ElectroComponentes León", "Electronics", "Guanajuato", 0.0015, 0.95, 1500),
    SupplierProfile("SUP-006", "Fundición Industrial SLP", "Castings", "San Luis Potosí", 0.0095, 0.78, 800),
    SupplierProfile("SUP-007", "MetroTooling & Dies", "Machined Parts", "Querétaro", 0.0012, 0.96, 950),
    SupplierProfile("SUP-008", "Tornillería del Norte", "Fasteners", "Nuevo León", 0.0072, 0.82, 4000),
    SupplierProfile("SUP-009", "Plásticos Técnicos Bajío", "Polymers", "Guanajuato", 0.0031, 0.91, 2100),
    SupplierProfile("SUP-010", "AlumCastings Celaya", "Castings", "Guanajuato", 0.0040, 0.89, 1100),
]


def generate_iqc_dataset(n_lots: int = 600, seed: int = 42) -> pd.DataFrame:
    """Create synthetic IQC lot inspection and delivery records."""
    rng = np.random.default_rng(seed)
    start_date = pd.Timestamp("2025-01-01")
    end_date = pd.Timestamp("2025-12-31")
    total_days = (end_date - start_date).days

    records: list[dict] = []
    for idx in range(1, n_lots + 1):
        sup = SUPPLIERS[int(rng.integers(0, len(SUPPLIERS)))]
        promised_offset = int(rng.integers(7, total_days))
        promised_date = start_date + pd.Timedelta(days=promised_offset)

        is_on_time = rng.random() < sup.on_time_prob
        delay_days = 0 if is_on_time else int(rng.integers(1, 8))
        if is_on_time and rng.random() < 0.25:
            delay_days = -int(rng.integers(1, 3))
        actual_delivery_date = promised_date + pd.Timedelta(days=delay_days)
        receipt_date = actual_delivery_date

        lot_qty = int(max(100, rng.normal(sup.avg_lot_qty, sup.avg_lot_qty * 0.2)))
        sample_rate = 0.15 if lot_qty >= 1000 else 0.25
        inspected_qty = int(max(20, round(lot_qty * sample_rate)))

        defective_qty = int(rng.binomial(inspected_qty, sup.defect_rate))
        defect_ratio = defective_qty / inspected_qty

        if defective_qty == 0:
            lot_status = "Accepted"
            defect_type = "None"
        elif defect_ratio <= 0.015:
            lot_status = "Conditional"
            defect_type = str(rng.choice(DEFECT_TYPES))
        else:
            lot_status = "Rejected"
            defect_type = str(rng.choice(DEFECT_TYPES))

        scar_issued = lot_status == "Rejected"
        if scar_issued:
            scar_status = "Closed" if rng.random() < 0.72 else "Open"
        else:
            scar_status = "N/A"

        records.append(
            {
                "lot_id": f"LOT-{idx:04d}",
                "supplier_id": sup.supplier_id,
                "supplier_name": sup.supplier_name,
                "commodity": sup.commodity,
                "region": sup.region,
                "receipt_date": receipt_date.strftime("%Y-%m-%d"),
                "promised_date": promised_date.strftime("%Y-%m-%d"),
                "actual_delivery_date": actual_delivery_date.strftime("%Y-%m-%d"),
                "lot_qty": lot_qty,
                "inspected_qty": inspected_qty,
                "defective_qty": defective_qty,
                "lot_status": lot_status,
                "defect_type": defect_type,
                "scar_issued": int(scar_issued),
                "scar_status": scar_status,
            }
        )

    df = pd.DataFrame(records).sort_values("receipt_date").reset_index(drop=True)
    return df


def save_dataset(df: pd.DataFrame, output_path: Path = CSV_PATH) -> Path:
    """Persist generated IQC dataset to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return output_path


if __name__ == "__main__":
    dataset = generate_iqc_dataset()
    path = save_dataset(dataset)
    print(f"Generated {len(dataset)} IQC lots -> {path}")
