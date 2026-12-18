#!/usr/bin/env python3
"""
Daily updater for Binance Spot klines into yearly Parquet files on Hugging Face.
Intervals: 3m, 5m, 15m, 30m (Binance has no 10m; using 15m instead)
Stores one Parquet per symbol/interval/year for efficient storage and updates.
"""

import os
import sys
import zipfile
import io
import requests
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from datetime import datetime, timedelta, timezone
from huggingface_hub import HfApi, create_repo, upload_file
from huggingface_hub.utils import RepositoryNotFoundError

HF_TOKEN = os.getenv("HF_TOKEN")
HF_REPO = os.getenv("HF_REPO", "puito123/binance-klines-yearly")
SYMBOLS = os.getenv("SYMBOLS", "BTCUSDT,ETHUSDT,BNBUSDT,SOLUSDT,XRPUSDT").split(",")
INTERVALS = ["3m", "5m", "15m", "30m"]
BASE_URL = "https://data.binance.vision/data/spot/daily/klines"

COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades", "taker_buy_base",
    "taker_buy_quote", "ignore"
]

def get_yesterday():
    return (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")

def download_daily(symbol, interval, date_str):
    url = f"{BASE_URL}/{symbol}/{interval}/{symbol}-{interval}-{date_str}.zip"
    r = requests.get(url, timeout=60)
    if r.status_code == 404:
        print(f"  No data for {symbol} {interval} {date_str}")
        return None
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        csv_name = z.namelist()[0]
        with z.open(csv_name) as f:
            # Handle possible header
            first = f.read(100).decode(errors="ignore")
            f.seek(0)
            if first.startswith("open_time"):
                df = pd.read_csv(f)
            else:
                df = pd.read_csv(f, header=None, names=COLUMNS)
    # Convert timestamps (may be us or ms)
    for col in ["open_time", "close_time"]:
        if df[col].max() > 1e15:  # microseconds
            df[col] = pd.to_datetime(df[col], unit="us", utc=True)
        else:
            df[col] = pd.to_datetime(df[col], unit="ms", utc=True)
    df = df.drop(columns=["ignore"], errors="ignore")
    return df

def update_yearly(symbol, interval, date_str, df_new):
    year = date_str[:4]
    filename = f"{year}/{symbol}_{interval}.parquet"
    local_path = f"/tmp/{symbol}_{interval}_{year}.parquet"
    
    api = HfApi(token=HF_TOKEN)
    
    # Try download existing
    try:
        api.hf_hub_download(
            repo_id=HF_REPO,
            filename=filename,
            repo_type="dataset",
            local_dir="/tmp",
            local_dir_use_symlinks=False
        )
        existing = pd.read_parquet(f"/tmp/{filename}")
        combined = pd.concat([existing, df_new]).drop_duplicates(subset=["open_time"]).sort_values("open_time")
    except Exception:
        combined = df_new.sort_values("open_time")
    
    combined.to_parquet(local_path, compression="zstd", index=False)
    
    # Upload
    api.upload_file(
        path_or_fileobj=local_path,
        path_in_repo=filename,
        repo_id=HF_REPO,
        repo_type="dataset",
        commit_message=f"Update {symbol} {interval} {date_str}"
    )
    print(f"  Updated {filename} ({len(combined)} rows)")
    os.remove(local_path)

def main():
    if not HF_TOKEN:
        print("HF_TOKEN not set")
        sys.exit(1)
    
    api = HfApi(token=HF_TOKEN)
    try:
        api.repo_info(HF_REPO, repo_type="dataset")
    except RepositoryNotFoundError:
        create_repo(HF_REPO, repo_type="dataset", token=HF_TOKEN, private=False, exist_ok=True)
        print(f"Created dataset {HF_REPO}")
    
    date_str = get_yesterday()
    print(f"Updating data for {date_str}")
    
    for symbol in SYMBOLS:
        symbol = symbol.strip().upper()
        for interval in INTERVALS:
            print(f"Processing {symbol} {interval}...")
            df = download_daily(symbol, interval, date_str)
            if df is not None and not df.empty:
                update_yearly(symbol, interval, date_str, df)
            else:
                print(f"  Skipped (no data)")

if __name__ == "__main__":
    main()
