# csv_reader.py
import io
import re
import csv
import pandas as pd


_HEBREW_RE = re.compile(r"[\u0590-\u05FF]")  # Hebrew unicode range


def _decode_bytes(b: bytes) -> str:
    # common for Israel exports
    for enc in ("utf-8-sig", "utf-8", "cp1255", "windows-1255", "cp1252"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def _sniff_delimiter(sample: str) -> str:
    try:
        return csv.Sniffer().sniff(sample, delimiters=[",", ";", "\t"]).delimiter
    except Exception:
        return ","


def read_electricity_csv_simple(uploaded_file):
    """
    Rule-based reader:
    - If Hebrew detected -> assume IEC format:
        * client name is in A4
        * table starts at A13 (row 13) with headers on that row
        * columns order always: date, time, kWh
    - Else: normal CSV with headers in row 1 (pd.read_csv default)
    Returns: (df, client_name, meta)
    """
    raw = uploaded_file.getvalue()
    text = _decode_bytes(raw)
    lines = text.splitlines()

    sample = "\n".join(lines[:20])
    delimiter = _sniff_delimiter(sample)

    # Hebrew detection (first ~30 lines is enough)
    first_block = "\n".join(lines[:30])
    is_hebrew_export = bool(_HEBREW_RE.search(first_block))

    client_name = ""
    if len(lines) >= 4:
        row4 = next(csv.reader([lines[3]], delimiter=delimiter), [])
        if row4:
            client_name = str(row4[0]).strip().replace("\ufeff", "")

    if is_hebrew_export:
        # A13 means: skip first 12 rows, row 13 is header
        df = pd.read_csv(
            io.StringIO(text),
            delimiter=delimiter,
            skiprows=12,
        )

        # Take first 3 columns in fixed order (date, time, kWh)
        df = df.iloc[:, :3].copy()
        df.columns = ["date", "time", "kWh"]

    else:
        df = pd.read_csv(io.StringIO(text), delimiter=delimiter)

        # Expect columns already named date/time/kWh OR first 3 columns
        cols = [c.lower().strip() for c in df.columns]
        if {"date", "time", "kwh"}.issubset(set(cols)):
            # normalize names
            rename_map = {}
            for c in df.columns:
                lc = c.lower().strip()
                if lc == "kwh":
                    rename_map[c] = "kWh"
                elif lc == "date":
                    rename_map[c] = "date"
                elif lc == "time":
                    rename_map[c] = "time"
            df = df.rename(columns=rename_map)[["date", "time", "kWh"]].copy()
        else:
            df = df.iloc[:, :3].copy()
            df.columns = ["date", "time", "kWh"]

    # Clean and types
    df["date"] = df["date"].astype(str).str.strip().str.replace('"', "", regex=False)
    df["time"] = df["time"].astype(str).str.strip().str.replace('"', "", regex=False)
    df["kWh"] = pd.to_numeric(df["kWh"], errors="coerce")
    df = df.dropna(subset=["kWh"])

    meta = {
        "delimiter": delimiter,
        "hebrew_export": is_hebrew_export,
        "table_start_row": 13 if is_hebrew_export else 1,
    }
    return df, client_name, meta