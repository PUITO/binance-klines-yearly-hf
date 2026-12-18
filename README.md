# Binance Klines Yearly HF Updater

Daily automatic update of Binance Spot klines (3m, 5m, 15m, 30m) into yearly Parquet files on Hugging Face.

> Note: Binance does not have a 10m interval. Using 15m instead of the requested 10m.

## Features
- Downloads previous day's data from [data.binance.vision](https://data.binance.vision)
- Stores one compressed Parquet file per symbol / interval / year
- Creates the HF dataset repo if it does not exist
- Appends new data with deduplication
- Scheduled via GitHub Actions

## Setup
1. Add your Hugging Face token as a repository secret named `HF_TOKEN`
   - Go to Settings → Secrets and variables → Actions → New repository secret
2. Adjust `SYMBOLS` in the workflow or env if needed
3. Manual run: Actions → Daily Binance Klines Update → Run workflow

## Data Structure on HF
```
puito123/binance-klines-yearly/
├── 2024/
│   ├── BTCUSDT_3m.parquet
│   ├── BTCUSDT_5m.parquet
│   └── ...
├── 2025/
│   └── ...
└── 2026/
    └── ...
```

Each Parquet uses zstd compression for optimal size.
