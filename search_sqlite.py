import sqlite3
import json
import re
import sys
import os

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

class SAPTableFinderSQLite:
    """
    Zero-Dependency SAP Table and T-Code Search Engine powered by SQLite FTS5 and BM25 ranking.
    Supports optional module/modules filtering.
    """
    def __init__(self, db_path="sap_tables.db"):
        resolved_path = get_resource_path(db_path) if not os.path.isabs(db_path) and not os.path.exists(db_path) else db_path
        if not os.path.exists(resolved_path):
            raise FileNotFoundError(f"Database file '{db_path}' not found. Please run build_sqlite_db.py first.")
        self.db_path = resolved_path

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def get_modules(self):
        """
        Return list of distinct modules with full name and table count.
        """
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT t.module, 
                   COALESCE(MAX(tc.module_name), t.module) AS module_name, 
                   COUNT(DISTINCT t.table_name) AS table_count
            FROM tables t
            LEFT JOIN tcodes tc ON t.module = tc.module
            WHERE t.module IS NOT NULL AND t.module != ''
            GROUP BY t.module
            ORDER BY t.module
        """)
        rows = cur.fetchall()
        conn.close()
        return [
            {
                "module": r["module"],
                "name": r["module_name"] or r["module"],
                "count": r["table_count"]
            }
            for r in rows
        ]

    def get_table_details(self, table_name, cur=None):
        """Fetch table metadata, key fields, and sample fields."""
        should_close = False
        if cur is None:
            conn = self._get_connection()
            cur = conn.cursor()
            should_close = True

        cur.execute("""
            SELECT table_name, module, devclass, short_description, field_count, key_field_count, fk_relationship_count
            FROM tables
            WHERE table_name = ? COLLATE NOCASE
        """, (table_name,))
        tbl = cur.fetchone()
        if not tbl:
            if should_close:
                conn.close()
            return None

        # Fetch key fields
        cur.execute("""
            SELECT field_name, description, data_type, length
            FROM table_fields
            WHERE table_name = ? AND is_key = 1
            ORDER BY position
        """, (table_name,))
        key_fields = [f"{r['field_name']} ({r['description']})" for r in cur.fetchall()]

        # Fetch sample non-key fields
        cur.execute("""
            SELECT field_name, description
            FROM table_fields
            WHERE table_name = ?
            ORDER BY position
            LIMIT 10
        """, (table_name,))
        sample_fields = [f"{r['field_name']} ({r['description']})" for r in cur.fetchall()]

        res = {
            "table": tbl["table_name"],
            "description": tbl["short_description"],
            "module": tbl["module"],
            "package": tbl["devclass"] or "N/A",
            "field_count": tbl["field_count"],
            "key_field_count": tbl["key_field_count"],
            "fk_relationship_count": tbl["fk_relationship_count"],
            "key_fields": key_fields,
            "sample_fields": ", ".join(sample_fields)
        }

        if should_close:
            conn.close()
        return res

    def get_full_table_info(self, table_name):
        """
        Fetch full detailed schema (all fields with properties) and associated T-codes.
        """
        conn = self._get_connection()
        cur = conn.cursor()

        details = self.get_table_details(table_name, cur)
        if not details:
            conn.close()
            return None

        # All fields
        cur.execute("""
            SELECT position, field_name, is_key, data_element, check_table, data_type, length, decimals, description
            FROM table_fields
            WHERE table_name = ? COLLATE NOCASE
            ORDER BY position
        """, (table_name,))
        fields = [dict(r) for r in cur.fetchall()]

        # Associated T-codes (by devclass and by module)
        devclass = details["package"]
        module = details["module"]

        cur.execute("""
            SELECT tcode, description, module, devclass, pgmna
            FROM tcodes
            WHERE (devclass = ? AND devclass != '') OR (module = ? AND module != '')
            ORDER BY tcode
            LIMIT 50
        """, (devclass, module))
        tcodes = [dict(r) for r in cur.fetchall()]

        conn.close()
        return {
            "table_info": details,
            "fields": fields,
            "tcodes": tcodes
        }

    def search(self, query: str, top_k: int = 10, modules: list = None):
        """
        Search for SAP tables using exact routing (Table, T-code, Field) or BM25 full-text ranking.
        Optionally filter by selected module or list of modules (e.g. ['FI', 'CO'] or 'SD').
        """
        query_clean = query.strip()
        if not query_clean:
            return {"match_type": "none", "query": query, "results": []}

        # Normalize module filter
        selected_modules = []
        if modules:
            if isinstance(modules, str):
                selected_modules = [m.strip().upper() for m in modules.split(",") if m.strip()]
            elif isinstance(modules, (list, tuple, set)):
                selected_modules = [str(m).strip().upper() for m in modules if str(m).strip()]

        query_upper = query_clean.upper()
        conn = self._get_connection()
        cur = conn.cursor()

        # ----------------------------------------------------
        # Path A: Exact Table Name Match
        # ----------------------------------------------------
        cur.execute("""
            SELECT table_name, module FROM tables WHERE table_name = ? COLLATE NOCASE
        """, (query_upper,))
        exact_table = cur.fetchone()
        if exact_table:
            tbl_mod = (exact_table["module"] or "").upper()
            if not selected_modules or tbl_mod in selected_modules:
                details = self.get_table_details(exact_table["table_name"], cur)
                conn.close()
                return {
                    "match_type": "direct_table",
                    "query": query,
                    "filter_modules": selected_modules,
                    "results": [details]
                }

        # ----------------------------------------------------
        # Path B: Exact T-Code Match
        # ----------------------------------------------------
        cur.execute("""
            SELECT tcode, description, module, devclass, pgmna
            FROM tcodes
            WHERE tcode = ? COLLATE NOCASE
        """, (query_upper,))
        tcode_row = cur.fetchone()
        if tcode_row:
            tc_desc = tcode_row["description"]
            tc_mod = tcode_row["module"]
            tc_dev = tcode_row["devclass"]

            # Find matching tables by devclass or module
            matching_tables = []
            if tc_dev:
                cur.execute("""
                    SELECT table_name, module FROM tables WHERE devclass = ? COLLATE NOCASE
                """, (tc_dev,))
                matching_tables = cur.fetchall()

            if not matching_tables and tc_mod:
                cur.execute("""
                    SELECT table_name, module FROM tables WHERE module = ? COLLATE NOCASE
                """, (tc_mod,))
                matching_tables = cur.fetchall()

            results = []
            for r in matching_tables:
                tbl_mod = (r["module"] or "").upper()
                if not selected_modules or tbl_mod in selected_modules:
                    details = self.get_table_details(r["table_name"], cur)
                    if details:
                        details["tcode_info"] = f"{tcode_row['tcode']}: {tc_desc}"
                        results.append(details)

            conn.close()
            return {
                "match_type": "direct_tcode",
                "query": query,
                "tcode": tcode_row["tcode"],
                "tcode_description": tc_desc,
                "module": tc_mod,
                "package": tc_dev,
                "filter_modules": selected_modules,
                "results": results
            }

        # ----------------------------------------------------
        # Path C: Exact Field Name Match
        # ----------------------------------------------------
        cur.execute("""
            SELECT DISTINCT tf.table_name, tf.field_name, tf.description, t.module
            FROM table_fields tf
            JOIN tables t ON tf.table_name = t.table_name
            WHERE tf.field_name = ? COLLATE NOCASE
        """, (query_upper,))
        field_matches = cur.fetchall()
        if field_matches and len(query_upper) >= 3 and not " " in query_clean:
            results = []
            for fm in field_matches:
                tbl_mod = (fm["module"] or "").upper()
                if not selected_modules or tbl_mod in selected_modules:
                    details = self.get_table_details(fm["table_name"], cur)
                    if details:
                        details["matched_field"] = f"{fm['field_name']}: {fm['description']}"
                        results.append(details)
            if results:
                conn.close()
                return {
                    "match_type": "direct_field",
                    "query": query,
                    "filter_modules": selected_modules,
                    "results": results[:top_k]
                }

        # ----------------------------------------------------
        # Path C2: Multi-Field Intersect Search (;)
        # ----------------------------------------------------
        if ";" in query:
            terms = [t.strip() for t in query.split(";") if t.strip()]
            if len(terms) >= 2:
                intersect_queries = []
                params = []
                for term in terms:
                    intersect_queries.append("""
                        SELECT table_name 
                        FROM table_fields 
                        WHERE description LIKE ? OR field_name LIKE ?
                    """)
                    params.extend([f"%{term}%", f"%{term}%"])
                
                final_query = "\nINTERSECT\n".join(intersect_queries)
                
                if selected_modules:
                    placeholders = ",".join(["?"] * len(selected_modules))
                    final_query = f"""
                        SELECT DISTINCT sq.table_name, t.module 
                        FROM ({final_query}) as sq
                        JOIN tables t ON sq.table_name = t.table_name
                        WHERE t.module IN ({placeholders})
                    """
                    params.extend(selected_modules)
                else:
                    final_query = f"""
                        SELECT DISTINCT sq.table_name, t.module 
                        FROM ({final_query}) as sq
                        JOIN tables t ON sq.table_name = t.table_name
                    """
                
                cur.execute(final_query, params)
                multi_matches = cur.fetchall()
                
                if multi_matches:
                    results = []
                    for row in multi_matches:
                        details = self.get_table_details(row["table_name"], cur)
                        if details:
                            details["match_snippet"] = f"Fields matched: {', '.join(terms)}"
                            results.append(details)
                    
                    if results:
                        conn.close()
                        return {
                            "match_type": "multi_field_intersect",
                            "query": query,
                            "filter_modules": selected_modules,
                            "results": results[:top_k]
                        }

        # ----------------------------------------------------
        # Path D: BM25 Full-Text Natural Language Search
        # ----------------------------------------------------
        words = re.findall(r'\w+', query_clean)
        if not words:
            conn.close()
            return {"match_type": "none", "query": query, "results": []}

        # Build FTS5 query with prefix wildcarding
        fts_query = " ".join([f'"{w}"*' for w in words])

        # Prepare module filter clause if active
        module_clause = ""
        params = [fts_query]
        if selected_modules:
            placeholders = ",".join(["?"] * len(selected_modules))
            module_clause = f" AND module IN ({placeholders})"
            params.extend(selected_modules)
        params.append(top_k)

        try:
            cur.execute(f"""
                SELECT 
                    table_name,
                    module,
                    devclass,
                    short_description,
                    bm25(tables_fts, 10.0, 5.0, 5.0, 3.0, 1.0, 0.5) AS rank_score,
                    snippet(tables_fts, 4, '[', ']', '...', 15) AS field_snippet
                FROM tables_fts
                WHERE tables_fts MATCH ?{module_clause}
                ORDER BY rank_score ASC
                LIMIT ?
            """, params)
            fts_rows = cur.fetchall()
        except sqlite3.OperationalError:
            # Fallback for special syntax queries
            simple_query = " OR ".join([f'"{w}"' for w in words])
            params[0] = simple_query
            cur.execute(f"""
                SELECT 
                    table_name,
                    module,
                    devclass,
                    short_description,
                    bm25(tables_fts, 10.0, 5.0, 5.0, 3.0, 1.0, 0.5) AS rank_score,
                    snippet(tables_fts, 4, '[', ']', '...', 15) AS field_snippet
                FROM tables_fts
                WHERE tables_fts MATCH ?{module_clause}
                ORDER BY rank_score ASC
                LIMIT ?
            """, params)
            fts_rows = cur.fetchall()

        results = []
        for row in fts_rows:
            tbl_name = row["table_name"]
            score = row["rank_score"]
            normalized_score = round(max(10.0, 100.0 / (1.0 + abs(score) * 0.15)), 1)
            
            details = self.get_table_details(tbl_name, cur)
            if details:
                details["bm25_score"] = round(score, 3)
                details["confidence"] = normalized_score
                details["match_snippet"] = row["field_snippet"]
                results.append(details)

        conn.close()
        return {
            "match_type": "bm25_search",
            "query": query,
            "filter_modules": selected_modules,
            "results": results
        }

def format_terminal_output(res):
    """Format search results nicely for terminal display."""
    match_type = res.get("match_type", "unknown")
    query = res.get("query", "")
    filter_mods = res.get("filter_modules", [])
    results = res.get("results", [])

    filter_str = f" [Filtered: {', '.join(filter_mods)}]" if filter_mods else ""
    print(f"\n=======================================================")
    print(f" Query: '{query}'{filter_str} | Match Type: {match_type.upper()} ({len(results)} results)")
    print(f"=======================================================")

    if not results:
        print("  No matching SAP tables found.")
        return

    for i, r in enumerate(results, 1):
        tbl = r.get("table", "N/A")
        desc = r.get("description", "N/A")
        mod = r.get("module", "N/A")
        pkg = r.get("package", "N/A")
        conf = r.get("confidence")
        conf_str = f" | Confidence: {conf}%" if conf else ""

        print(f"\n[{i}] Table: {tbl} ({desc})")
        print(f"    Module: {mod} | Package: {pkg}{conf_str}")
        if r.get("key_fields"):
            print(f"    Key Fields: {', '.join(r['key_fields'][:5])}")
        if r.get("match_snippet"):
            print(f"    Match: {r['match_snippet']}")
        elif r.get("sample_fields"):
            print(f"    Sample Fields: {r['sample_fields'][:120]}...")

if __name__ == "__main__":
    finder = SAPTableFinderSQLite()
    print("=======================================================")
    print(" SAP Table & T-Code Discovery Engine (SQLite FTS5 / BM25)")
    print(" Zero External Dependencies | Instant Search (<1ms)")
    print("=======================================================")

    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        res = finder.search(query)
        format_terminal_output(res)
    else:
        while True:
            try:
                q = input("\nEnter SAP T-code, table name, or business description (or 'exit'): ")
            except (KeyboardInterrupt, EOFError):
                print("\nExiting.")
                break
            if not q or q.strip().lower() == "exit":
                break
            res = finder.search(q)
            format_terminal_output(res)
