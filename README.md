# SAP SE16 Table Discovery Engine_ECC

A lightweight, zero-dependency, high-speed offline search and discovery tool for SAP SE16/SE16N tables, technical fields, and transaction codes (T-codes).

---

## 📖 Documentation Links

* 👤 **[User Guide (Markdown)](USER_GUIDE.md)** / **[Interactive User Guide (HTML)](USER_GUIDE.html)**: End-user manual covering table search, T-code routing, multi-field relationship queries, schema inspection, SE16 clipboard tools, and CSV export.
* 🛠️ **[Developer & Maintenance Guide](DEVELOPER_GUIDE.md)**: Comprehensive guide for software engineers on data maintenance workflows, SQLite database rebuilding, automated test suites, PyInstaller packaging, technical architecture, and the SQLite FTS5 BM25 search engine design.

---

## Quick Start

### 1. Launch Desktop GUI Application
```bash
python app_ui.py
```
*Or double-click the pre-built standalone executable:*
```
dist/SAP SE16 Table Discovery Engine_ECC.exe
```

### 2. Interactive Terminal CLI
```bash
python search_sqlite.py
```

### 3. Run Automated Tests (10 Tests)
```bash
python -m unittest test_search_sqlite.py -v
```

---

## Project Structure

```
d:/Coding_Projects/SE16_Gemini/
├── data/                                      # Master source datasets (all 5 CSVs)
│   ├── tables.csv                             # Master table list (246 tables)
│   ├── table-fields.csv                       # Field definitions (15,934 fields)
│   ├── tcodes.csv                             # T-Code list & descriptions (3,750 T-Codes)
│   ├── table_dictionary.csv                   # SAP package mappings (DEVCLASS)
│   └── tcode_packages.csv                     # SAP program mappings (PGMNA)
├── dist/                                      # Compiled standalone binaries
│   └── SAP SE16 Table Discovery Engine_ECC.exe# Standalone Windows executable (~15.9 MB)
├── sap_tables.db                              # Compiled SQLite database & FTS5 index (~7.33 MB)
├── app_ui.py                                  # Desktop GUI application (Tkinter / TTK)
├── search_sqlite.py                           # Core search engine & CLI (SAPTableFinderSQLite)
├── build_sqlite_db.py                         # Database compiler & FTS5 index builder
├── test_search_sqlite.py                      # Automated test suite (10 test cases)
├── requirements.txt                           # Dependency declaration (Zero dependencies)
├── README.md                                  # Quick reference guide
├── USER_GUIDE.md                              # End-user walkthrough & feature documentation
├── USER_GUIDE.html                            # Styled interactive HTML user guide with Table of Contents
└── DEVELOPER_GUIDE.md                         # Developer maintenance & full tech stack architecture guide
```

---

## Key Features

1. **Sub-Millisecond Search (<1ms)**:
   - **Direct Table Name**: e.g., `BKPF`, `VBAK`, `MARA`, `BSEG`.
   - **Direct T-Code**: e.g., `FB03`, `VA03`, `ME23N` $\rightarrow$ returns linked tables.
   - **Direct Field Name**: e.g., `BSTNK`, `KOSTL`, `HKONT` $\rightarrow$ returns all tables containing the field.
   - **BM25 Natural Language**: e.g., *"general ledger account and cost center"*.
   - **Multi-Field Intersection**: Enter `vendor; material` to instantly find relationship/junction tables containing BOTH fields.
2. **Interactive Module Filter Bar**: Filter by `FI`, `CO`, `SD`, `MM`, `PP`, `PM`, `QM`, `PS`, `WM`, `HR`, `BASIS`.
3. **Table & Field Catalog**: Schema inspector with Key indicators (`🔑`), data types, lengths, check tables, and in-tab field search.
4. **SAP SE16 / SE16N Clipboard Tools**: One-click copy for table names, comma-separated fields, line-by-line fields (for SAP GUI pasting), and one-click **CSV export**.

---

## Building & Maintenance

### Rebuild Database from CSVs
```bash
python build_sqlite_db.py
```

### Recompile Standalone `.exe`
```bash
python -m PyInstaller --noconsole --onefile --clean --name="SAP SE16 Table Discovery Engine_ECC" --add-data="sap_tables.db;." app_ui.py
```
