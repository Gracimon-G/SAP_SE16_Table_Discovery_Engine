# SAP SE16 Table Discovery Engine (ECC) — Developer & Maintenance Guide

This document is intended for software engineers, database maintainers, and DevOps contributors maintaining or extending the **SAP SE16 Table Discovery Engine_ECC**. It covers data ingestion, maintenance workflows, test automation, packaging, and the full technical architecture behind the search engine.

---

## 1. Maintenance Guide: Adding New Tables, Fields & T-Codes

The engine's data source is completely modularized inside the **`data/`** directory.

### Source Files in `data/`

| File Name | Description | Key Columns |
| :--- | :--- | :--- |
| `data/tables.csv` | Master list of SAP tables & module assignments | `table_name`, `module`, `short_description`, `field_count`, `key_field_count`, `fk_relationship_count` |
| `data/table-fields.csv` | Full field specifications for each table | `table_name`, `position`, `field_name`, `is_key`, `data_element`, `check_table`, `data_type`, `length`, `decimals`, `description` |
| `data/tcodes.csv` | Master list of T-codes & descriptions | `tcode`, `description`, `module`, `module_name` |
| `data/table_dictionary.csv` | SAP package mappings from SE16XXL | `DD03L-TABNAME`, `DD02T-DDTEXT`, `DD03L-FIELDNAME`, `DD04T-DDTEXT`, `TADIR-DEVCLASS` |
| `data/tcode_packages.csv` | SAP program & package linkages from SE16XXL | `TSTC-TCODE`, `TSTC-PGMNA`, `TADIR-DEVCLASS` |

---

### Step-by-Step Maintenance Workflow

```
[ Update CSVs in data/ ] ──> [ python build_sqlite_db.py ] ──> [ Run Tests ] ──> [ PyInstaller Build ]
```

#### Step 1: Update the CSV Datasets
To add new tables, custom `Z`/`Y` tables, or missing T-codes, append or replace rows in the corresponding CSV files inside `data/`:
* To add a table: Add a row in `data/tables.csv` and append its fields to `data/table-fields.csv`.
* To add T-codes: Add rows to `data/tcodes.csv` and program package mappings to `data/tcode_packages.csv`.

#### Step 2: Rebuild the Database (`sap_tables.db`)
Run the database compiler script:
```bash
python build_sqlite_db.py
```
* **Execution Time**: ~1.0 second.
* **Output**: Generates a clean `sap_tables.db` (~7.33 MB) with all relational indexes and SQLite FTS5 BM25 virtual search tables.

#### Step 3: Run Automated Test Suite
Verify that all search routes, multi-field intersections, and module filters are functioning:
```bash
python -m unittest test_search_sqlite.py -v
```
*(All 10 test scenarios should pass in under 0.3s).*

#### Step 4: Recompile the Standalone `.exe`
Package the updated Python application and embedded database into a single standalone binary:
```bash
python -m PyInstaller --noconsole --onefile --clean --name="SAP SE16 Table Discovery Engine_ECC" --add-data="sap_tables.db;." app_ui.py
```
* **Output Binary**: `dist/SAP SE16 Table Discovery Engine_ECC.exe` (~15.9 MB).

---

## 2. Technical Stack & Search Architecture

| Layer | Technology | Architectural Rationale |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Zero external runtime dependencies. Uses only standard library modules (`sqlite3`, `tkinter`, `ttk`, `csv`, `webbrowser`, `urllib.parse`, `unittest`). |
| **Storage Engine** | SQLite 3 | Embedded, zero-configuration ACID database (`sap_tables.db`). Sub-millisecond response time with no server footprint. |
| **Full-Text Search Engine** | SQLite FTS5 (BM25) | Porter Stemming (`tokenize = 'porter unicode61'`) and Okapi BM25 relevance scoring. Avoids token truncation issues of neural models on 300+ field tables. |
| **GUI Framework** | Tkinter & `ttk` | Zero-dependency native desktop UI with an executive dark theme (`#0F172A`/`#1E293B`/`#3B82F6`), reactive focus handling, and responsive split-pane layout. |
| **Packaging** | PyInstaller 6.x | Single-file Windows `.exe` with dynamic runtime asset extraction via `sys._MEIPASS`. |

---

### The Core Challenge: Massive SAP Table Schemas
SAP enterprise tables are enormous. Core transactional and master data tables (such as `BSEG`, `VBAK`, `EKPO`, `MARA`) frequently possess **over 300+ technical fields** and complex German/English descriptive text.

When concatenating the table name, module, development package, program names, and all 300+ field descriptions into an indexable string, a single table definition easily exceeds **3,000 to 5,000 words**.

---

### Core Search Architecture Components

#### 🥑 1. Porter Stemming (`tokenize = 'porter unicode61'`)
* **Metaphor:** *Cutting vegetables down to the root before cooking.*
* **How it works:** When a user searches for `"invoicing"`, they also expect to match SAP tables described with `"invoice"`, `"invoices"`, or `"invoiced"`. 
* **The Porter Stemmer** automatically strips suffixes (`-ing`, `-ed`, `-s`, `-es`) from all tokens at index and query time, storing only the normalized root stem:
  $$\text{"invoices"} \longrightarrow \text{"invoic"}$$
  $$\text{"invoicing"} \longrightarrow \text{"invoic"}$$
  $$\text{"deliveries"} \longrightarrow \text{"deliveri"}$$
* **Benefit:** Users do not need to guess the exact grammatical tense or pluralization used in the original SAP ABAP data dictionary.

#### ⚖️ 2. Okapi BM25 Ranking Engine
* **Metaphor:** *A seasoned research librarian scoring the relevance of books on a shelf.*
* **How it works:** BM25 (Best Matching 25) is the probabilistic ranking function used as the industry standard by major search platforms (Elasticsearch, Lucene). It evaluates two key statistical metrics:
  1. **Term Rarity (Inverse Document Frequency - IDF):** Common terms (`"the"`, `"SAP"`) receive low weight, while rare domain terms (`"depreciation"`, `"rebate"`) receive **very high relevance weight**.
  2. **Document Length Normalization:** Normalizes scores so massive tables with 400 fields mentioning a word once in passing do not artificially outrank compact tables specifically about that topic.

#### ✂️ 3. Why FTS5 Outperforms Small Transformer Models (The 256-Token Truncation Problem)
* **Metaphor:** *A reader who reads only the first page of a 20-page technical manual and discards the remaining 19 pages.*
* **Small AI Embedding Model Limitation:** Lightweight transformer models (such as BERT, MiniLM, or ONNX embeddings) have a strict **maximum sequence length (context window limit)** of **256 to 512 tokens** (~150 to 300 words).
* **The Problem with SAP Tables:** When feeding an SAP table with 300+ fields into a lightweight embedding model, the model is forced to cut off the input after the first ~30 fields:

```
[ Field 1: MANDT   (Client) ]
[ Field 2: BUKRS   (Company Code) ]
[ Field 3: BELNR   (Accounting Document) ]
...
[ Field 28: KUNNR  (Customer Number) ]
----------------------- ⛔ 256-TOKEN AI HARD CUTOFF ⛔ -----------------------
[ Field 29: MATNR  (Material Number) ]   --> AI NEVER SEES THIS!
[ Field 30: WERKS  (Plant) ]             --> AI NEVER SEES THIS!
...
[ Field 315: DMBTR (Amount in LC) ]      --> AI NEVER SEES THIS!
```

If a user searched for a field located towards the bottom of the table, **the transformer model was completely blind to it**.

* **Why SQLite FTS5 Won:** FTS5 is a true inverted full-text index with **no sequence length limit**. It losslessly indexes all 15,934 fields across all 246 tables, requires **zero external AI dependencies or GPU runtimes**, and completes queries in **less than 0.5 milliseconds**.

---

### Architecture Comparison Table

| Evaluation Dimension | Small AI Embedding Models (BERT / MiniLM) | SQLite FTS5 (BM25 + Porter) |
| :--- | :--- | :--- |
| **Field Coverage (300+ Fields)** | ❌ **Truncated & Lossy** (blind after first ~30 fields) | ✅ **100% Full Schema Coverage** (all 15,934 fields) |
| **Search Response Latency** | 🐢 50ms – 300ms (matrix multiplication overhead) | ⚡ **< 1ms** (instant B-tree inverted index lookup) |
| **Runtime Dependencies** | 🐘 Heavy (PyTorch / ONNX Runtime / HuggingFace, ~500MB+) | 🪶 **Zero** (built directly into Python standard `sqlite3`) |
| **Morphological Matching** | Relies on approximate neural vector distance | ✅ **Deterministic Porter Stemming** (exact root stems) |
| **Multi-Field Relational Queries** | Hard to enforce strict multi-field boolean constraints | ✅ **Native SQL `INTERSECT`** across relational field tables |
| **Standalone Executable Size** | 📦 ~300 MB – 1 GB | 📦 **~15.9 MB** (single self-contained `.exe`) |

---

## 3. Database Schema & Indexes

```sql
-- 1. Master Table Catalog
CREATE TABLE tables (
    table_name TEXT PRIMARY KEY,
    module TEXT,
    devclass TEXT,
    short_description TEXT,
    field_count INTEGER,
    key_field_count INTEGER,
    fk_relationship_count INTEGER
);

-- 2. Field Dictionary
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
);

-- 3. T-Code Catalog
CREATE TABLE tcodes (
    tcode TEXT PRIMARY KEY,
    description TEXT,
    module TEXT,
    module_name TEXT,
    devclass TEXT,
    pgmna TEXT
);

-- 4. B-Tree Performance Indexes
CREATE INDEX idx_fields_name ON table_fields(field_name);
CREATE INDEX idx_fields_key ON table_fields(table_name, is_key);
CREATE INDEX idx_tcodes_devclass ON tcodes(devclass);
CREATE INDEX idx_tcodes_module ON tcodes(module);

-- 5. Full-Text Search Virtual Table (FTS5)
CREATE VIRTUAL TABLE tables_fts USING fts5(
    table_name,
    module UNINDEXED,
    devclass UNINDEXED,
    short_description,
    field_descriptions,
    tcode_descriptions,
    tokenize = 'porter unicode61'
);
```

---

## 4. Search Routing & Execution Algorithms (`search_sqlite.py`)

When a search query is submitted, the engine evaluates 5 deterministic routes:

```mermaid
flowchart TD
    Q[User Search Query] --> R1{Exact Table Name?}
    R1 -- Yes --> A[Route 1: Direct Table Schema & Key Fields]
    R1 -- No --> R2{Exact T-Code Match?}
    R2 -- Yes --> B[Route 2: Direct T-Code + Linked Tables by Package/Module]
    R2 -- No --> R3{Exact Field Name Match?}
    R3 -- Yes --> C[Route 3: Direct Field Match Across Tables]
    R3 -- No --> R4{Semicolon Separated Multi-Field?}
    R4 -- Yes --> D[Route 4: Relational Multi-Field Intersect Search]
    R4 -- No --> E[Route 5: BM25 Full-Text FTS5 Ranking]
    
    A --> F{Module Filter Active?}
    B --> F
    C --> F
    D --> F
    E --> F
    F -- Filter Applied --> OUT[Render Filtered Results]
    F -- No Filter --> OUT
```

### Route Descriptions:
1. **Route 1 (Direct Table Match)**: Exact match on `tables.table_name` ($O(1)$).
2. **Route 2 (Direct T-Code Match)**: Matches `tcodes.tcode` and pulls all tables mapped by `DEVCLASS` or module.
3. **Route 3 (Direct Field Match)**: Matches technical field names in `table_fields` (`idx_fields_name`).
4. **Route 4 (Multi-Field Intersect)**: Triggered when query contains semicolons (`;`). Generates dynamic SQL `INTERSECT` statements across `table_fields` to find relationship tables matching all terms.
5. **Route 5 (BM25 Natural Language Search)**:
   ```sql
   SELECT table_name, module, devclass, short_description,
          bm25(tables_fts, 10.0, 5.0, 5.0, 3.0, 1.0, 0.5) AS rank_score,
          snippet(tables_fts, 4, '[', ']', '...', 15) AS field_snippet
   FROM tables_fts
   WHERE tables_fts MATCH ? [AND module IN (...)]
   ORDER BY rank_score ASC
   LIMIT ?
   ```

---

## 5. Python API Integration

`SAPTableFinderSQLite` can be embedded directly into scripts, automated data pipelines, or backend services:

```python
from search_sqlite import SAPTableFinderSQLite

# Initialize search engine
finder = SAPTableFinderSQLite("sap_tables.db")

# 1. Search with module filter
results = finder.search("purchase order delivery", top_k=5, modules=["MM", "SD"])
for r in results["results"]:
    print(f"Table: {r['table']} | Description: {r['description']} | Module: {r['module']}")

# 2. Multi-field intersection query
rel_res = finder.search("vendor; material")
print("Relationship tables:", [t["table"] for t in rel_res["results"]])

# 3. Direct T-Code lookup
tcode_res = finder.search("FB03")
print("Associated tables:", [t["table"] for t in tcode_res["results"]])

# 4. Retrieve complete table schema
schema = finder.get_full_table_info("VBAK")
print(f"Total fields in VBAK: {len(schema['fields'])}")
for field in schema["fields"][:5]:
    print(f"  {field['field_name']} ({field['data_type']}{field['length']}): {field['description']}")
```

---

## 6. Dynamic Path Resolution Logic

To guarantee that the application finds `sap_tables.db` whether run as a `.py` script or as an unpacked PyInstaller binary, `search_sqlite.py` implements:

```python
def get_resource_path(relative_path="sap_tables.db"):
    """Get absolute path to resource, works for development and PyInstaller bundled .exe."""
    if hasattr(sys, '_MEIPASS'):
        bundle_path = os.path.join(sys._MEIPASS, relative_path)
        if os.path.exists(bundle_path):
            return bundle_path
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    exe_path = os.path.join(exe_dir, relative_path)
    if os.path.exists(exe_path):
        return exe_path
    return os.path.join(os.path.abspath("."), relative_path)
```
