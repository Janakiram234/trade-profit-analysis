import csv
import hashlib
from pathlib import Path
import duckdb

raw_dir = Path("data/raw/client")
log_path = Path("load_log.csv")

with log_path.open("r", encoding="utf-8", newline="") as f:
    log_rows = list(csv.DictReader(f))

con = duckdb.connect("data/warehouse.duckdb")
con.execute("DROP TABLE IF EXISTS raw_transactions")

first = True
for row in log_rows:
    file_path = raw_dir / row["file_name"]
    sql_path = file_path.as_posix().replace("'", "''")
    month = row["month"].replace("'", "''")
    fname = row["file_name"].replace("'", "''")

    select_sql = f"""
        SELECT
            '{month}' AS source_month,
            '{fname}' AS source_file,
            *
        FROM read_csv(
            '{sql_path}',
            header = true,
            all_varchar = true,
            delim = ',',
            quote = '"',
            escape = '"',
            strict_mode = false
        )
    """
    if first:
        con.execute(f"CREATE TABLE raw_transactions AS {select_sql}")
        first = False
    else:
        con.execute(f"INSERT INTO raw_transactions {select_sql}")

counts = dict(
    con.execute(
        "SELECT source_file, COUNT(*) FROM raw_transactions GROUP BY source_file"
    ).fetchall()
)
total_raw = con.execute("SELECT COUNT(*) FROM raw_transactions").fetchone()[0]
con.close()

for row in log_rows:
    file_path = raw_dir / row["file_name"]
    file_rows = int(row["file_data_rows"])
    loaded = int(counts.get(row["file_name"], 0))
    set_aside = 0
    diff = file_rows - (loaded + set_aside)
    sha_after = hashlib.sha256(file_path.read_bytes()).hexdigest()
    match = "YES" if sha_after == row["sha256_before"] else "NO"

    row["loaded_rows"] = str(loaded)
    row["set_aside_rows"] = str(set_aside)
    row["diff"] = str(diff)
    row["sha256_after"] = sha_after
    row["checksum_match"] = match
    print(
        f"{row['month']} | file={file_rows} | loaded={loaded} "
        f"| set_aside={set_aside} | diff={diff} | checksum={match}"
    )

with log_path.open("w", encoding="utf-8", newline="") as f:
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
    writer.writerows(log_rows)

print(f"TOTAL raw_transactions rows = {total_raw}")
