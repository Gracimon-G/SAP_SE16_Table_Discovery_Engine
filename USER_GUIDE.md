# SAP SE16 Table Discovery Engine (ECC) — User Guide

Welcome to the **SAP SE16 Table Discovery Engine_ECC**! This guide is designed for business users, SAP functional consultants, business analysts, and data professionals to help you navigate, discover, and export SAP table information effortlessly.

---

## 1. Quick Launch

### Running the Standalone Tool
* **File Location**: `dist/SAP SE16 Table Discovery Engine_ECC.exe`
* **Prerequisites**: **None**. (No Python, database setup, or admin privileges required).
* **Launch**: Simply double-click the `.exe` file to open the desktop application.

---

## 2. Search Capabilities

The search engine is lightning-fast (<1 millisecond) and supports 5 versatile search modes from the top search bar:

```
+-----------------------------------------------------------------------------------------------+
|  SAP SE16 Table Discovery Engine_ECC                                                          |
+-----------------------------------------------------------------------------------------------+
| [ 🔍 Input table name, T-code, or multi-field search... ] [ Search ] [ Clear (Esc) ]         |
+-----------------------------------------------------------------------------------------------+
```

### 1. Search by Table Name
Type any technical table name to instantly pull up its full metadata and field structure.
* *Examples:* `BKPF`, `BSEG`, `VBAK`, `VBAP`, `MARA`, `EKPO`, `KNA1`, `LFA1`

### 2. Search by SAP Transaction Code (T-Code)
Looking for the underlying database tables behind a specific SAP transaction? Type the T-code to see all tables associated with that transaction's package or module.
* *Examples:* 
  - `FB03` $\rightarrow$ Returns accounting document tables (`BKPF`, `BSEG`, `T030`, etc.)
  - `VA03` $\rightarrow$ Returns sales order tables (`VBAK`, `VBAP`, `VBEP`, etc.)
  - `ME23N` $\rightarrow$ Returns purchasing document tables (`EBAN`, `EKKO`, `EKPO`, etc.)

### 3. Search by Technical Field Name
Know the technical field name but not sure which tables contain it? Type the field name directly.
* *Examples:*
  - `BSTNK` $\rightarrow$ Shows customer purchase order reference tables (`VBAK`,`QMEL`, etc.)
  - `KOSTL` $\rightarrow$ Shows all tables containing Cost Centers (`CSKS`, `CSKB`, etc.)
  - `HKONT` $\rightarrow$ Shows General Ledger account tables (`BSEG`, `BSIS`, etc.)
  - `WERKS` $\rightarrow$ Shows all plant-level master/transaction tables.

### 4. Multi-Field Relationship Search (Separated by Semicolon `;`)
Need to find junction or bridge tables that link two or more business entities? Enter multiple field terms separated by a semicolon `;`.
* *Examples:*
  - `vendor; material` $\rightarrow$ Finds relationship tables connecting Vendors and Materials (e.g. `EKPO`, `EINA`, `MSEG`, `EBAN`).
  - `gl account; profit center` $\rightarrow$ Finds tables containing both G/L accounts and Profit Centers (`BKPF`, `BSEG`).

### 5. Natural Language & Business Descriptions
Describe what you are looking for in plain English:
* *Examples:*
  - `"account description"`
  - `"purchase order delivery date"`
  - `"material stock balance"`
  - `"billing document invoice customer"`

---

## 3. User Interface Features & Walkthrough

```
+------------------------------------+----------------------------------------------------------+
| Matching Tables (4)                | BKPF — Accounting Document Header                        |
|                                    | MODULE: FI | PACKAGE: FBAS | FIELDS: 115 | KEYS: 4       |
| Table   Module Table_Description   +----------------------------------------------------------+
| BKPF    FI     Accounting Header   | [ Fields Catalog ] [ Associated T-Codes ] [ SE16 Export ]|
| BSEG    FI     Accounting Segment  | -------------------------------------------------------- |
| SKAT       FI   GL Account Master Text | 🔑 MANDT   (Client)                     CLNT (3)         |
|                                    | 🔑 BUKRS   (Company Code)               CHAR (4)         |
|                                    | 🔑 BELNR   (Accounting Document Number) CHAR (10)        |
|                                    | 🔑 GJAHR   (Fiscal Year)                NUMC (4)         |
+------------------------------------+----------------------------------------------------------+
```

### Module Filter Chips
Click the module chips below the search bar to restrict search results to specific SAP functional modules:
* `FI` (Financial Accounting)
* `CO` (Controlling / Management Accounting)
* `SD` (Sales & Distribution)
* `MM` (Materials Management)
* `PP` (Production Planning)
* `PM` (Plant Maintenance)
* `QM` (Quality Management)
* `PS` (Project Systems)
* `WM` (Warehouse Management)
* `HR` (Human Resources)
* `BASIS` (System & ABAP Administration)

---

### Tab 1: Fields Catalog (Schema Inspector)
When you select a table from the left pane, the **Fields Catalog** displays the table's schema:
* **Position (`#`)**: Field sequence number.
* **Key Indicator (`🔑`)**: Highlights primary key fields.
* **Field Name**: Technical ABAP field name (e.g. `BELNR`, `BUKRS`).
* **Field Description**: Business description of the field.
* **Data Element**: The SAP data dictionary element.
* **Type & Length**: Data type and maximum character length (e.g., `CHAR 10`, `NUMC 4`, `CURR 13.2`).
* **Check Table**: Foreign key relationship validation table (e.g., `T001`, `TVAK`).
* **🔍 Search Fields Filter Bar**: Type inside the `Filter fields by name...` box at the top of the tab to filter fields within the currently selected table.

---

### Tab 2: Associated T-Codes
Shows all SAP transaction codes linked to the active table through:
* **Package (`DEVCLASS`)**: Transactions belonging to the same SAP development package.
* **Module Linkage**: Related transactions within the same functional module.
* **Program (`PGMNA`)**: The underlying ABAP executable program.

---

### Tab 3: SE16 & Export Helpers
Quick-action clipboard and file export tools designed for day-to-day SAP GUI operations:

1. **`📋 Copy Table Name`**: Copies the technical table name to your clipboard.
2. **`🔑 Copy Key Fields`**: Copies comma-separated primary keys (e.g. `MANDT, BUKRS, BELNR, GJAHR`).
3. **`📝 Copy Fields (Comma-Separated)`**: Copies all fields as a comma-separated list (ideal for SQL SELECT statements or BI ingestion).
4. **`📑 Copy Fields (Line-by-Line)`**: Formats fields one per line—**ideal for pasting directly into SAP GUI SE16 / SE16N multi-selection windows**!
5. **`📁 Export Field Catalog to CSV`**: Exports the complete field dictionary (with keys, types, and descriptions) of the active table into a clean `.csv` spreadsheet file on your computer.
6. **`💾 Copy SQL Query`**: Copies a pre-formatted ANSI SQL SELECT statement template ready for use in Snowflake, BigQuery, DBeaver, or PowerBI.

---

## 4. Keyboard Shortcuts & Tips

* **`Esc` (Escape Key)**: Instantly resets the application to its default clean state (clears the search bar, resets module filters, and clears the schema inspector).
* **Draggable Splitter (Divider)**: Click and drag the vertical line between the left and right panes to adjust their widths to your screen preference.
