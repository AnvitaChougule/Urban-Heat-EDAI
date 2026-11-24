import pyarrow.parquet as pq
import pandas as pd

table = pq.read_table("data/pune_dataset.parquet", columns=["cell_id", "year", "season", "LST"])
df = table.to_pandas()
df25 = df[df["year"] == 2025]
print("2025 season breakdown:")
print(df25["season"].value_counts())
print("\nMean LST per season in 2025:")
print(df25.groupby("season")["LST"].mean())
print("\nUnique cells in 2025:", df25["cell_id"].nunique())
