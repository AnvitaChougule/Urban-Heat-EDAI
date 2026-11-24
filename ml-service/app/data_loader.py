import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
import pyarrow.parquet as pq
import pandas as pd
import numpy as np
from app.config import settings

logger = logging.getLogger(__name__)

class DataLoader:
    _metadata_cache: Optional[Dict[str, Any]] = None

    @classmethod
    def get_dataset_metadata(cls, parquet_path: Optional[Path] = None) -> Dict[str, Any]:
        if cls._metadata_cache is not None:
            return cls._metadata_cache

        path = parquet_path or settings.DATASET_PATH
        if not path.exists():
            raise FileNotFoundError(f"Parquet file not found at {path}")

        pf = pq.ParquetFile(path)
        schema = pf.schema_arrow

        cols_info = []
        for name in schema.names:
            field = schema.field(name)
            cols_info.append({
                "name": name,
                "type": str(field.type),
                "nullable": field.nullable
            })

        # Read small sample of year column to get historical year coverage
        years_df = pq.read_table(path, columns=["year"]).to_pandas()
        unique_years = sorted([int(y) for y in years_df["year"].dropna().unique()])
        year_counts = {int(k): int(v) for k, v in years_df["year"].value_counts().items()}

        cls._metadata_cache = {
            "total_rows": int(pf.metadata.num_rows),
            "num_row_groups": int(pf.num_row_groups),
            "total_columns": len(schema.names),
            "columns": cols_info,
            "column_names": schema.names,
            "historical_years": unique_years,
            "year_counts": year_counts,
            "file_size_bytes": path.stat().st_size,
            "file_size_mb": round(path.stat().st_size / (1024 * 1024), 2)
        }
        return cls._metadata_cache

    @classmethod
    def read_filtered_historical(
        cls,
        columns: List[str],
        start_year: int = 2020,
        end_year: int = 2024,
        sample_frac: Optional[float] = None
    ) -> pd.DataFrame:
        """
        Reads historical records from Parquet with column projection and quality filters.
        Reproduces Cell 7 data loading logic:
          - Year between start_year and end_year
          - usable == True
          - valid_frac >= 0.60
          - season notna and != 'nan'
        """
        path = settings.DATASET_PATH
        pf = pq.ParquetFile(path)
        available = set(pf.schema_arrow.names)
        read_cols = sorted(set(columns) & available)

        # Ensure quality filter and temporal columns are loaded
        for req in ["year", "season", "usable", "valid_frac", "cell_id"]:
            if req in available and req not in read_cols:
                read_cols.append(req)

        logger.info(f"Loading {len(read_cols)} columns from {path} for years {start_year}-{end_year}")
        df = pd.read_parquet(path, columns=read_cols)

        # 1. Filter year range
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        df = df[df["year"].between(start_year, end_year)].copy()

        # 2. Quality filter: usable
        if "usable" in df.columns:
            df = df[df["usable"].fillna(False).astype(bool)].copy()

        # 3. Quality filter: valid_frac >= 0.60
        if "valid_frac" in df.columns:
            df = df[pd.to_numeric(df["valid_frac"], errors="coerce") >= 0.60].copy()

        # 4. Clean season
        if "season" in df.columns:
            df["season"] = df["season"].astype(str)
            df = df[df["season"].notna() & (df["season"] != "nan")].copy()

        if sample_frac and 0.0 < sample_frac < 1.0:
            # Sample whole CELLS (every date of each chosen cell), not random rows: per-cell trends in the forecast need
            # each cell's full history; a random-row sample left 2-3 scattered dates per cell and produced wild slopes.
            if "cell_id" in df.columns:
                cells = pd.Series(df["cell_id"].unique()).sample(frac=sample_frac, random_state=42)
                df = df[df["cell_id"].isin(set(cells))].copy()
            else:
                df = df.sample(frac=sample_frac, random_state=42).copy()

        logger.info(f"Loaded and filtered {len(df)} historical rows")
        return df
