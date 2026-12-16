import argparse
from pathlib import Path

from pipeline.ingest import ingest_agmarknet_files, ingest_client_files
from pipeline.load_warehouse import load_warehouse


def run_pipeline(
    client_dir: Path, agmarknet_dir: Path, clean_dir: Path, database_path: Path
) -> dict[str, int]:
    ingest_client_files(client_dir, clean_dir)
    ingest_agmarknet_files(agmarknet_dir, clean_dir)
    return load_warehouse(clean_dir, database_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild HarvestIQ warehouse from raw files.")
    parser.add_argument("--client-dir", type=Path, default=Path("data/raw/client"))
    parser.add_argument("--agmarknet-dir", type=Path, default=Path("data/raw/agmarknet"))
    parser.add_argument("--clean-dir", type=Path, default=Path("data/clean"))
    parser.add_argument("--database", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    counts = run_pipeline(args.client_dir, args.agmarknet_dir, args.clean_dir, args.database)
    print(f"Pipeline succeeded: {counts}")


if __name__ == "__main__":
    main()
