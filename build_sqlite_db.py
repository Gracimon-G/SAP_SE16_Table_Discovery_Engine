import sqlite3
import csv
import os
import sys

def read_csv_dict(file_path):
    """Safely read CSV into a list of dicts trying multiple encodings."""
    for enc in ["utf-8-sig", "utf-8", "latin-1", "cp1252"]:
        try:
            with open(file_path, "r", encoding=enc) as f:
                reader = csv.DictReader(f)
                return list(reader)
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    raise FileNotFoundError(f"Cannot read file: {file_path}")

def build_sqlite_database(db_path="sap_tables.db"):
    """
    Ingest all 5 SAP CSV files into an optimized SQLite database with FTS5 search.
    """
    print(f"Building SQLite database: {db_path}...")
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            pass

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 1. Create relational tables
    cur.execute("""
        CREATE TABLE tables (
            table_name TEXT PRIMARY KEY,
            module TEXT,
            devclass TEXT,
            short_description TEXT,
            field_count INTEGER,
            key_field_count INTEGER,
            fk_relationship_count INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE table_fields (
            table_name TEXT,
            position INTEGER,
            field_name TEXT,
            is_key INTEGER,
            data_element TEXT,
            check_table TEXT,
            data_type TEXT,
            length INTEGER,
            decimals INTEGER,
            description TEXT,
            PRIMARY KEY (table_name, position)
        )
    """)

    cur.execute("""
        CREATE TABLE tcodes (
            tcode TEXT PRIMARY KEY,
            description TEXT,
            module TEXT,
            module_name TEXT,
            devclass TEXT,
            pgmna TEXT
        )
    """)

    # 2. Ingest table_dictionary.csv for DEVCLASS mapping
    table_devclass_map = {}
    dict_csv = None
    for cand in ["data/table_dictionary.csv", "table_dictionary.csv"]:
        if os.path.exists(cand):
            dict_csv = cand
            break
    if dict_csv:
        dict_rows = read_csv_dict(dict_csv)
        for row in dict_rows:
            tbl = row.get("DD03L-TABNAME") or row.get("TABNAME")
            dev = row.get("TADIR-DEVCLASS") or row.get("DEVCLASS")
            if tbl and dev and tbl not in table_devclass_map:
                table_devclass_map[tbl.strip()] = dev.strip()

    # 3. Ingest tcode_packages.csv for T-code DEVCLASS & PGMNA mapping
    tcode_pkg_map = {}
    pkg_csv = None
    for cand in ["data/tcode_packages.csv", "tcode_packages.csv"]:
        if os.path.exists(cand):
            pkg_csv = cand
            break
    if pkg_csv:
        pkg_rows = read_csv_dict(pkg_csv)
        for row in pkg_rows:
            tc = row.get("TSTC-TCODE") or row.get("TCODE")
            pgm = row.get("TSTC-PGMNA") or row.get("PGMNA") or ""
            dev = row.get("TADIR-DEVCLASS") or row.get("DEVCLASS") or ""
            if tc:
                tcode_pkg_map[tc.strip().upper()] = (dev.strip(), pgm.strip())

    # 4. Ingest data/tables.csv
    tables_csv = "data/tables.csv" if os.path.exists("data/tables.csv") else "tables.csv"
    table_rows = read_csv_dict(tables_csv)
    for row in table_rows:
        tbl_name = row.get("table_name", "").strip()
        module = row.get("module", "").strip()
        desc = row.get("short_description", "").strip()
        f_count = int(row.get("field_count", 0) or 0)
        k_count = int(row.get("key_field_count", 0) or 0)
        fk_count = int(row.get("fk_relationship_count", 0) or 0)
        devclass = table_devclass_map.get(tbl_name, "")

        cur.execute("""
            INSERT OR REPLACE INTO tables (table_name, module, devclass, short_description, field_count, key_field_count, fk_relationship_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (tbl_name, module, devclass, desc, f_count, k_count, fk_count))

    print(f"  -> Ingested {len(table_rows)} tables into 'tables'.")

    # 5. Ingest data/table-fields.csv (or table-fields.csv / table-field.csv)
    fields_csv = None
    for cand in ["data/table-fields.csv", "data/table-field.csv", "table-fields.csv", "table-field.csv"]:
        if os.path.exists(cand):
            fields_csv = cand
            break
            
    if fields_csv:
        field_rows = read_csv_dict(fields_csv)
        field_records = []
        for r in field_rows:
            field_records.append((
                r.get("table_name", "").strip(),
                int(r.get("position", 0) or 0),
                r.get("field_name", "").strip(),
                int(r.get("is_key", 0) or 0),
                r.get("data_element", "").strip(),
                r.get("check_table", "").strip(),
                r.get("data_type", "").strip(),
                int(r.get("length", 0) or 0),
                int(r.get("decimals", 0) or 0),
                r.get("description", "").strip() or r.get("field_name", "").strip()
            ))
        cur.executemany("""
            INSERT OR REPLACE INTO table_fields (table_name, position, field_name, is_key, data_element, check_table, data_type, length, decimals, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, field_records)
        print(f"  -> Ingested {len(field_records)} fields into 'table_fields'.")

    # 6. Ingest data/tcodes.csv
    tcodes_csv = "data/tcodes.csv" if os.path.exists("data/tcodes.csv") else "tcodes.csv"
    tcode_rows = read_csv_dict(tcodes_csv)
    tcode_records = []
    for r in tcode_rows:
        tc = r.get("tcode", "").strip().upper()
        desc = r.get("description", "").strip()
        mod = r.get("module", "").strip()
        mod_name = r.get("module_name", "").strip()
        dev, pgm = tcode_pkg_map.get(tc, ("", ""))
        tcode_records.append((tc, desc, mod, mod_name, dev, pgm))

    # Also add any tcodes from tcode_packages.csv that were not in tcodes.csv
    existing_tcs = {r[0] for r in tcode_records}
    for tc, (dev, pgm) in tcode_pkg_map.items():
        if tc not in existing_tcs:
            tcode_records.append((tc, f"Transaction {tc}", "", "", dev, pgm))

    cur.executemany("""
        INSERT OR REPLACE INTO tcodes (tcode, description, module, module_name, devclass, pgmna)
        VALUES (?, ?, ?, ?, ?, ?)
    """, tcode_records)
    print(f"  -> Ingested {len(tcode_records)} T-codes into 'tcodes'.")

    # 7. Create indexes
    cur.execute("CREATE INDEX idx_fields_table ON table_fields (table_name)")
    cur.execute("CREATE INDEX idx_fields_name ON table_fields (field_name)")
    cur.execute("CREATE INDEX idx_tcodes_tcode ON tcodes (tcode)")
    cur.execute("CREATE INDEX idx_tcodes_module ON tcodes (module)")
    cur.execute("CREATE INDEX idx_tcodes_devclass ON tcodes (devclass)")
    cur.execute("CREATE INDEX idx_tables_module ON tables (module)")
    cur.execute("CREATE INDEX idx_tables_devclass ON tables (devclass)")

    # 8. Create FTS5 Virtual Table with Porter stemming
    cur.execute("""
        CREATE VIRTUAL TABLE tables_fts USING fts5(
            table_name,
            module,
            devclass,
            short_description,
            fields_text,
            tcodes_text,
            tokenize = 'porter unicode61'
        )
    """)

    # Populate FTS5 table
    # Pre-aggregate fields per table
    cur.execute("""
        SELECT table_name, group_concat(
            field_name || ' ' || description,
            ', '
        )
        FROM (
            SELECT table_name, field_name, description
            FROM table_fields
            ORDER BY table_name, position
        )
        GROUP BY table_name
    """)
    table_fields_aggregated = dict(cur.fetchall())

    # Pre-aggregate T-codes per module and DEVCLASS
    cur.execute("""
        SELECT module, group_concat(tcode || ' ' || description, ', ')
        FROM tcodes
        WHERE module != ''
        GROUP BY module
    """)
    module_tcodes_aggregated = dict(cur.fetchall())

    cur.execute("""
        SELECT devclass, group_concat(tcode || ' ' || description, ', ')
        FROM tcodes
        WHERE devclass != ''
        GROUP BY devclass
    """)
    devclass_tcodes_aggregated = dict(cur.fetchall())

    # Fetch all tables and insert into FTS5
    cur.execute("SELECT table_name, module, devclass, short_description FROM tables")
    tables_list = cur.fetchall()

    fts_records = []
    for tbl_name, mod, dev, desc in tables_list:
        f_text = table_fields_aggregated.get(tbl_name, "")
        
        # Combine T-codes from module and devclass
        tc_parts = []
        if dev and dev in devclass_tcodes_aggregated:
            tc_parts.append(devclass_tcodes_aggregated[dev])
        if mod and mod in module_tcodes_aggregated:
            tc_parts.append(module_tcodes_aggregated[mod])
        tc_text = ", ".join(tc_parts)

        fts_records.append((tbl_name, mod, dev, desc, f_text, tc_text))

    cur.executemany("""
        INSERT INTO tables_fts (table_name, module, devclass, short_description, fields_text, tcodes_text)
        VALUES (?, ?, ?, ?, ?, ?)
    """, fts_records)

    conn.commit()
    conn.close()

    db_size = os.path.getsize(db_path) / (1024 * 1024)
    print(f"Successfully generated {db_path} ({db_size:.2f} MB) with FTS5 BM25 index.")
    return db_path

if __name__ == "__main__":
    build_sqlite_database()
