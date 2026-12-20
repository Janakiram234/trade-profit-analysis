import csv
import hashlib
from pathlib import Path
import duckdb

raw_dir = Path("data/raw/client")
files = sorted(raw_dir.glob("KFA_trades_*.csv"))

rows = []
for p in files:
    sha_before = hashlib.sha256(p.read_bytes()).hexdigest()
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        next(reader, None)  # skip header
        data_rows = sum(1 for _ in reader)
    month = p.stem.replace("KFA_trades_", "").replace("_", "-")
    rows.append({
        "month": month,
        "file_name": p.name,
        "file_data_rows": data_rows,
        "loaded_rows": "",
        "set_aside_rows": 0,
        "diff": "",
        "sha256_before": sha_before,
        "sha256_after": "",
        "checksum_match": "",
    })
    print(f"{month} | {p.name} | data_rows={data_rows} | sha256={sha_before[:16]}...")

with Path("load_log.csv").open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "month",
            "file_name",
            "file_data_rows",
            "loaded_rows",
            "set_aside_rows",
            "diff",
            "sha256_before",
            "sha256_after",
            "checksum_match",
        ],
    )
    writer.writeheader()
    writer.writerows(rows)

con = duckdb.connect("data/warehouse.duckdb", read_only=True)
print("DuckDB tables:", con.execute("SHOW TABLES").fetchall())
con.close()
