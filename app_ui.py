import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import time
import os
import sys
import csv
import webbrowser
import urllib.parse

from search_sqlite import SAPTableFinderSQLite, get_resource_path

# Modern Dark Theme Color Palette
THEME = {
    "bg_dark": "#0F172A",       # Slate 900
    "bg_card": "#1E293B",       # Slate 800
    "bg_input": "#0F172A",      # Slate 900
    "bg_hover": "#334155",      # Slate 700
    "border": "#334155",        # Slate 700
    "primary": "#3B82F6",       # Blue 500
    "primary_hover": "#2563EB", # Blue 600
    "accent": "#06B6D4",        # Cyan 500
    "success": "#10B981",       # Emerald 500
    "warning": "#F59E0B",       # Amber 500
    "text_main": "#F8FAFC",     # Slate 50
    "text_muted": "#94A3B8",    # Slate 400
    "text_dim": "#64748B",      # Slate 500
    "selected": "#1E3A8A",      # Deep Blue
    "chip_bg": "#1E293B",
    "chip_active": "#2563EB"
}

SEARCH_PLACEHOLDER = "Input table name, T-code, or multi-field description search (separated by ;) e.g. 'Vendor; material'"
FIELD_PLACEHOLDER = "Filter fields by name, description, or data element..."

class SAPDiscoveryApp(tk.Tk):
    def __init__(self, db_path="sap_tables.db"):
        super().__init__()

        self.title("SAP SE16 Table Discovery Engine_ECC")
        
        # Canvas dimensions: Default and minimum width set to 1320
        self.geometry("1320x780")
        self.minsize(1320, 680)
        self.configure(bg=THEME["bg_dark"])

        # Initialize Search Engine
        self.db_path = get_resource_path("sap_tables.db")
        if not os.path.exists(self.db_path):
            messagebox.showerror("Database Not Found", f"Cannot find '{self.db_path}'. Please ensure 'sap_tables.db' is present.")
            sys.exit(1)

        self.finder = SAPTableFinderSQLite(self.db_path)
        self.modules_list = self.finder.get_modules()
        self.selected_modules = {} # module_code -> BooleanVar

        self.current_results = []
        self.current_table_info = None

        self._configure_styles()
        self._build_ui()
        self._setup_keybindings()

    def _configure_styles(self):
        """Configure TTK widget styling."""
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # Global Treeview style
        self.style.configure(
            "Treeview",
            background=THEME["bg_card"],
            foreground=THEME["text_main"],
            fieldbackground=THEME["bg_card"],
            rowheight=28,
            font=("Segoe UI", 9),
            borderwidth=0
        )
        self.style.configure(
            "Treeview.Heading",
            background="#111827",
            foreground=THEME["text_main"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=5
        )
        self.style.map(
            "Treeview",
            background=[("selected", THEME["primary"])],
            foreground=[("selected", "#FFFFFF")]
        )
        self.style.map(
            "Treeview.Heading",
            background=[("active", "#1F2937")]
        )

        # Notebook tabs
        self.style.configure(
            "TNotebook",
            background=THEME["bg_dark"],
            borderwidth=0
        )
        self.style.configure(
            "TNotebook.Tab",
            background=THEME["bg_card"],
            foreground=THEME["text_muted"],
            font=("Segoe UI", 9, "bold"),
            padding=[16, 6]
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", THEME["primary"])],
            foreground=[("selected", "#FFFFFF")]
        )

        # Scrollbar
        self.style.configure(
            "Vertical.TScrollbar",
            background=THEME["bg_card"],
            troughcolor=THEME["bg_dark"],
            borderwidth=0,
            arrowsize=12
        )

    def _setup_keybindings(self):
        """Setup global keyboard shortcuts."""
        # Esc resets tool to default clean state
        self.bind("<Escape>", lambda e: self.reset_to_default())

    def _build_ui(self):
        """Build the complete application UI."""
        # Main Container
        main_frame = tk.Frame(self, bg=THEME["bg_dark"])
        main_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        # ----------------------------------------------------
        # 1. Header Bar
        # ----------------------------------------------------
        header_frame = tk.Frame(main_frame, bg=THEME["bg_dark"])
        header_frame.pack(fill=tk.X, pady=(0, 10))

        title_badge = tk.Label(
            header_frame,
            text=" SAP SE16 ",
            bg=THEME["primary"],
            fg="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padx=6,
            pady=2
        )
        title_badge.pack(side=tk.LEFT, padx=(0, 8))

        title_lbl = tk.Label(
            header_frame,
            text="Table Discovery Engine_ECC",
            bg=THEME["bg_dark"],
            fg=THEME["text_main"],
            font=("Segoe UI", 14, "bold")
        )
        title_lbl.pack(side=tk.LEFT)

        subtitle_lbl = tk.Label(
            header_frame,
            text="  Instant Zero-Dependency SQLite FTS5 / BM25",
            bg=THEME["bg_dark"],
            fg=THEME["accent"],
            font=("Segoe UI", 10, "italic")
        )
        subtitle_lbl.pack(side=tk.LEFT)

        # Stats Badge on right
        self.stats_lbl = tk.Label(
            header_frame,
            text="246 Tables | 15,934 Fields | 3,750 T-Codes",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9),
            padx=10,
            pady=4,
            relief="solid",
            bd=1
        )
        self.stats_lbl.pack(side=tk.RIGHT)

        # ----------------------------------------------------
        # 2. Search Box Card with Placeholder
        # ----------------------------------------------------
        search_card = tk.Frame(main_frame, bg=THEME["bg_card"], bd=1, relief="solid", highlightbackground=THEME["border"])
        search_card.pack(fill=tk.X, pady=(0, 8), ipady=4)

        search_inner = tk.Frame(search_card, bg=THEME["bg_card"])
        search_inner.pack(fill=tk.X, padx=12, pady=6)

        search_icon = tk.Label(search_inner, text="🔍", bg=THEME["bg_card"], fg=THEME["accent"], font=("Segoe UI", 12))
        search_icon.pack(side=tk.LEFT, padx=(0, 8))

        self.search_entry = tk.Entry(
            search_inner,
            bg=THEME["bg_input"],
            fg=THEME["text_dim"],
            insertbackground=THEME["text_main"],
            font=("Segoe UI", 11),
            relief="flat",
            bd=6
        )
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.search_entry.insert(0, SEARCH_PLACEHOLDER)

        # Placeholder focus events
        self.search_entry.bind("<FocusIn>", self._on_search_focus_in)
        self.search_entry.bind("<FocusOut>", self._on_search_focus_out)
        self.search_entry.bind("<Return>", lambda e: self.do_search())

        # Search Button
        btn_search = tk.Button(
            search_inner,
            text="Search",
            bg=THEME["primary"],
            activebackground=THEME["primary_hover"],
            fg="#FFFFFF",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=20,
            pady=4,
            cursor="hand2",
            command=self.do_search
        )
        btn_search.pack(side=tk.LEFT, padx=(0, 6))

        # Clear / Reset Button
        btn_clear = tk.Button(
            search_inner,
            text="Clear (Esc)",
            bg=THEME["bg_hover"],
            activebackground=THEME["border"],
            fg=THEME["text_main"],
            activeforeground=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.reset_to_default
        )
        btn_clear.pack(side=tk.LEFT)

        # ----------------------------------------------------
        # 3. Module Filter Chips Bar
        # ----------------------------------------------------
        filter_frame = tk.Frame(main_frame, bg=THEME["bg_dark"])
        filter_frame.pack(fill=tk.X, pady=(0, 8))

        filter_lbl = tk.Label(
            filter_frame,
            text="Filter by Module:",
            bg=THEME["bg_dark"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9, "bold")
        )
        filter_lbl.pack(side=tk.LEFT, padx=(0, 8))

        # Select All / Clear Toggle buttons
        btn_all_mods = tk.Button(
            filter_frame,
            text="Select All",
            bg=THEME["bg_card"],
            fg=THEME["accent"],
            activebackground=THEME["bg_hover"],
            font=("Segoe UI", 8),
            relief="flat",
            padx=6,
            pady=1,
            cursor="hand2",
            command=self.select_all_modules
        )
        btn_all_mods.pack(side=tk.LEFT, padx=(0, 4))

        btn_none_mods = tk.Button(
            filter_frame,
            text="Clear Filters",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            activebackground=THEME["bg_hover"],
            font=("Segoe UI", 8),
            relief="flat",
            padx=6,
            pady=1,
            cursor="hand2",
            command=self.clear_module_filters
        )
        btn_none_mods.pack(side=tk.LEFT, padx=(0, 12))

        # Module Checkboxes container
        self.chips_container = tk.Frame(filter_frame, bg=THEME["bg_dark"])
        self.chips_container.pack(side=tk.LEFT, fill=tk.X, expand=True)

        for mod_info in self.modules_list:
            mod_code = mod_info["module"]
            var = tk.BooleanVar(value=False)
            self.selected_modules[mod_code] = var

            chk = tk.Checkbutton(
                self.chips_container,
                text=f"{mod_code} ({mod_info['count']})",
                variable=var,
                bg=THEME["bg_dark"],
                fg=THEME["text_main"],
                selectcolor=THEME["bg_card"],
                activebackground=THEME["bg_dark"],
                activeforeground=THEME["primary"],
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
                command=self.do_search
            )
            chk.pack(side=tk.LEFT, padx=3)

        # ----------------------------------------------------
        # 4. Main Paned Content Area (Left: Results, Right: Details)
        # Default Sash Position: Leftmost position (width=390)
        # ----------------------------------------------------
        paned = tk.PanedWindow(main_frame, orient=tk.HORIZONTAL, bg=THEME["border"], bd=0, sashwidth=6, sashrelief="flat")
        paned.pack(fill=tk.BOTH, expand=True)

        # --- LEFT PANE: Results List (Set to leftmost default position) ---
        left_frame = tk.Frame(paned, bg=THEME["bg_card"])
        paned.add(left_frame, minsize=380, width=390)

        left_header = tk.Frame(left_frame, bg=THEME["bg_card"])
        left_header.pack(fill=tk.X, padx=10, pady=8)

        self.results_count_lbl = tk.Label(
            left_header,
            text="Matching Tables (0)",
            bg=THEME["bg_card"],
            fg=THEME["text_main"],
            font=("Segoe UI", 10, "bold")
        )
        self.results_count_lbl.pack(side=tk.LEFT)

        self.match_type_badge = tk.Label(
            left_header,
            text="",
            bg=THEME["bg_card"],
            fg=THEME["accent"],
            font=("Segoe UI", 9, "italic")
        )
        self.match_type_badge.pack(side=tk.RIGHT)

        # Results Treeview (Heading: Table_Description)
        tree_scroll = ttk.Scrollbar(left_frame, orient="vertical", style="Vertical.TScrollbar")
        self.results_tree = ttk.Treeview(
            left_frame,
            columns=("table", "module", "desc"),
            show="headings",
            yscrollcommand=tree_scroll.set
        )
        tree_scroll.config(command=self.results_tree.yview)

        self.results_tree.heading("table", text="Table")
        self.results_tree.heading("module", text="Module")
        self.results_tree.heading("desc", text="Table_Description")

        self.results_tree.column("table", width=85, minwidth=70, anchor="w")
        self.results_tree.column("module", width=60, minwidth=50, anchor="center")
        self.results_tree.column("desc", width=230, minwidth=140, anchor="w")

        self.results_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=(0, 8))
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 4), pady=(0, 8))
        self.results_tree.bind("<<TreeviewSelect>>", self.on_table_selected)

        # --- RIGHT PANE: Details Inspector (Spacious default area) ---
        right_frame = tk.Frame(paned, bg=THEME["bg_dark"])
        paned.add(right_frame, minsize=800)

        # Header Info Card
        self.detail_card = tk.Frame(right_frame, bg=THEME["bg_card"], bd=1, relief="solid", highlightbackground=THEME["border"])
        self.detail_card.pack(fill=tk.X, padx=8, pady=(0, 8), ipady=6)

        self.tbl_title_lbl = tk.Label(
            self.detail_card,
            text="Select a table to view schema details",
            bg=THEME["bg_card"],
            fg=THEME["text_main"],
            font=("Segoe UI", 13, "bold")
        )
        self.tbl_title_lbl.pack(anchor="w", padx=12, pady=(6, 2))

        self.tbl_desc_lbl = tk.Label(
            self.detail_card,
            text="Type a keyword or T-code above to search, or select any table to inspect fields and T-codes.",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9),
            wraplength=840,
            justify="left"
        )
        self.tbl_desc_lbl.pack(anchor="w", padx=12, pady=(0, 6))

        # Badges Bar
        self.badges_bar = tk.Frame(self.detail_card, bg=THEME["bg_card"])
        self.badges_bar.pack(fill=tk.X, padx=12, pady=(0, 4))

        self.badge_module = tk.Label(self.badges_bar, text="MODULE: --", bg="#1E3A8A", fg="#FFFFFF", font=("Segoe UI", 8, "bold"), padx=6, pady=2)
        self.badge_module.pack(side=tk.LEFT, padx=(0, 6))

        self.badge_package = tk.Label(self.badges_bar, text="PACKAGE: --", bg="#065F46", fg="#FFFFFF", font=("Segoe UI", 8, "bold"), padx=6, pady=2)
        self.badge_package.pack(side=tk.LEFT, padx=(0, 6))

        self.badge_fields = tk.Label(self.badges_bar, text="FIELDS: 0", bg="#374151", fg="#FFFFFF", font=("Segoe UI", 8, "bold"), padx=6, pady=2)
        self.badge_fields.pack(side=tk.LEFT, padx=(0, 6))

        self.badge_keys = tk.Label(self.badges_bar, text="KEYS: 0", bg="#92400E", fg="#FFFFFF", font=("Segoe UI", 8, "bold"), padx=6, pady=2)
        self.badge_keys.pack(side=tk.LEFT, padx=(0, 6))

        # Detail Tabs (Fields / T-Codes / Export)
        self.notebook = ttk.Notebook(right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8)

        # Tab 1: Fields Catalog
        fields_tab = tk.Frame(self.notebook, bg=THEME["bg_card"])
        self.notebook.add(fields_tab, text=" Fields Catalog ")

        # Fields Filter Bar with prominent search icon
        fields_filter_bar = tk.Frame(fields_tab, bg=THEME["bg_card"])
        fields_filter_bar.pack(fill=tk.X, padx=8, pady=6)

        field_search_icon = tk.Label(
            fields_filter_bar,
            text="🔍",
            bg=THEME["bg_card"],
            fg=THEME["accent"],
            font=("Segoe UI", 11)
        )
        field_search_icon.pack(side=tk.LEFT, padx=(0, 6))

        tk.Label(
            fields_filter_bar,
            text="Filter Fields:",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9, "bold")
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.field_filter_entry = tk.Entry(
            fields_filter_bar,
            bg=THEME["bg_input"],
            fg=THEME["text_dim"],
            insertbackground=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            bd=4
        )
        self.field_filter_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.field_filter_entry.insert(0, FIELD_PLACEHOLDER)
        self.field_filter_entry.bind("<FocusIn>", self._on_field_filter_focus_in)
        self.field_filter_entry.bind("<FocusOut>", self._on_field_filter_focus_out)
        self.field_filter_entry.bind("<KeyRelease>", lambda e: self.filter_fields_view())

        # Fields Treeview (Heading: Field_Description)
        f_scroll = ttk.Scrollbar(fields_tab, orient="vertical", style="Vertical.TScrollbar")
        self.fields_tree = ttk.Treeview(
            fields_tab,
            columns=("pos", "key", "name", "element", "type", "len", "check", "desc"),
            show="headings",
            yscrollcommand=f_scroll.set
        )
        f_scroll.config(command=self.fields_tree.yview)

        self.fields_tree.heading("pos", text="#")
        self.fields_tree.heading("key", text="Key")
        self.fields_tree.heading("name", text="Field Name")
        self.fields_tree.heading("element", text="Data Element")
        self.fields_tree.heading("type", text="Type")
        self.fields_tree.heading("len", text="Length")
        self.fields_tree.heading("check", text="Check Table")
        self.fields_tree.heading("desc", text="Field_Description")

        self.fields_tree.column("pos", width=40, minwidth=35, anchor="center")
        self.fields_tree.column("key", width=45, minwidth=40, anchor="center")
        self.fields_tree.column("name", width=125, minwidth=90, anchor="w")
        self.fields_tree.column("element", width=125, minwidth=90, anchor="w")
        self.fields_tree.column("type", width=60, minwidth=45, anchor="center")
        self.fields_tree.column("len", width=55, minwidth=40, anchor="center")
        self.fields_tree.column("check", width=100, minwidth=70, anchor="w")
        self.fields_tree.column("desc", width=360, minwidth=200, anchor="w")

        self.fields_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0), pady=(0, 6))
        f_scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 4), pady=(0, 6))

        # Tab 2: Associated T-Codes
        tcodes_tab = tk.Frame(self.notebook, bg=THEME["bg_card"])
        self.notebook.add(tcodes_tab, text=" Associated T-Codes ")

        tc_scroll = ttk.Scrollbar(tcodes_tab, orient="vertical", style="Vertical.TScrollbar")
        self.tcodes_tree = ttk.Treeview(
            tcodes_tab,
            columns=("tcode", "desc", "module", "devclass", "pgmna"),
            show="headings",
            yscrollcommand=tc_scroll.set
        )
        tc_scroll.config(command=self.tcodes_tree.yview)

        self.tcodes_tree.heading("tcode", text="T-Code")
        self.tcodes_tree.heading("desc", text="Description")
        self.tcodes_tree.heading("module", text="Module")
        self.tcodes_tree.heading("devclass", text="Package")
        self.tcodes_tree.heading("pgmna", text="Program")

        self.tcodes_tree.column("tcode", width=100, minwidth=80, anchor="w")
        self.tcodes_tree.column("desc", width=340, minwidth=200, anchor="w")
        self.tcodes_tree.column("module", width=80, minwidth=60, anchor="center")
        self.tcodes_tree.column("devclass", width=90, minwidth=70, anchor="center")
        self.tcodes_tree.column("pgmna", width=150, minwidth=100, anchor="w")

        self.tcodes_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0), pady=6)
        tc_scroll.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 4), pady=6)

        # Tab 3: SE16 & Export Helper
        export_tab = tk.Frame(self.notebook, bg=THEME["bg_card"])
        self.notebook.add(export_tab, text=" SE16 & Export Helpers ")

        export_inner = tk.Frame(export_tab, bg=THEME["bg_card"])
        export_inner.pack(fill=tk.BOTH, expand=True, padx=16, pady=12)

        # Section 1: SAP SE16 Clipboard Tools
        tk.Label(
            export_inner,
            text="SAP SE16 / SE16N Quick Copy & Export Actions:",
            bg=THEME["bg_card"],
            fg=THEME["text_main"],
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", pady=(0, 8))

        # Row 1: Copy actions
        btn_row_1 = tk.Frame(export_inner, bg=THEME["bg_card"])
        btn_row_1.pack(fill=tk.X, pady=(0, 8))

        tk.Button(
            btn_row_1,
            text="Copy Table Name",
            bg=THEME["primary"],
            activebackground=THEME["primary_hover"],
            fg="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.copy_table_name
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row_1,
            text="Copy Key Fields",
            bg=THEME["bg_hover"],
            fg=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.copy_key_fields
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row_1,
            text="Copy Fields (Comma-Separated)",
            bg=THEME["bg_hover"],
            fg=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.copy_fields_comma
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            btn_row_1,
            text="Copy Fields (Line-by-Line for SAP GUI)",
            bg=THEME["bg_hover"],
            fg=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            command=self.copy_fields_lines
        ).pack(side=tk.LEFT)

        # Row 2: CSV Export (prominently visible)
        btn_row_2 = tk.Frame(export_inner, bg=THEME["bg_card"])
        btn_row_2.pack(fill=tk.X, pady=(0, 14))

        tk.Button(
            btn_row_2,
            text="📁 Export Field Catalog to CSV",
            bg=THEME["success"],
            activebackground="#059669",
            fg="#FFFFFF",
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=16,
            pady=5,
            cursor="hand2",
            command=self.export_fields_csv
        ).pack(side=tk.LEFT, padx=(0, 8))

        # Section 2: SQL Query Template
        tk.Label(
            export_inner,
            text="SQL / Data Warehouse Query Template (Snowflake, BigQuery, DBeaver):",
            bg=THEME["bg_card"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", pady=(4, 4))

        self.sql_text = tk.Text(
            export_inner,
            height=6,
            bg=THEME["bg_input"],
            fg=THEME["text_main"],
            insertbackground=THEME["text_main"],
            font=("Consolas", 9),
            relief="flat",
            bd=6
        )
        self.sql_text.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        sql_btn_row = tk.Frame(export_inner, bg=THEME["bg_card"])
        sql_btn_row.pack(fill=tk.X)

        tk.Button(
            sql_btn_row,
            text="Copy SQL Query",
            bg=THEME["bg_hover"],
            fg=THEME["text_main"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=3,
            cursor="hand2",
            command=self.copy_sql
        ).pack(side=tk.LEFT)

        # ----------------------------------------------------
        # 5. Status Footer
        # ----------------------------------------------------
        footer_frame = tk.Frame(main_frame, bg=THEME["bg_dark"])
        footer_frame.pack(fill=tk.X, pady=(6, 0))

        self.status_lbl = tk.Label(
            footer_frame,
            text="Ready | Type a query to search, or press Esc to reset",
            bg=THEME["bg_dark"],
            fg=THEME["text_muted"],
            font=("Segoe UI", 8)
        )
        self.status_lbl.pack(side=tk.LEFT)

        self.exec_time_lbl = tk.Label(
            footer_frame,
            text="Speed: <1ms",
            bg=THEME["bg_dark"],
            fg=THEME["success"],
            font=("Segoe UI", 8, "bold")
        )
        self.exec_time_lbl.pack(side=tk.RIGHT)

    # ----------------------------------------------------
    # Placeholder Event Handlers
    # ----------------------------------------------------
    def _on_search_focus_in(self, event):
        if self.search_entry.get() == SEARCH_PLACEHOLDER:
            self.search_entry.delete(0, tk.END)
            self.search_entry.config(fg=THEME["text_main"])

    def _on_search_focus_out(self, event):
        if not self.search_entry.get().strip():
            self.search_entry.delete(0, tk.END)
            self.search_entry.insert(0, SEARCH_PLACEHOLDER)
            self.search_entry.config(fg=THEME["text_dim"])

    def _on_field_filter_focus_in(self, event):
        if self.field_filter_entry.get() == FIELD_PLACEHOLDER:
            self.field_filter_entry.delete(0, tk.END)
            self.field_filter_entry.config(fg=THEME["text_main"])

    def _on_field_filter_focus_out(self, event):
        if not self.field_filter_entry.get().strip():
            self.field_filter_entry.delete(0, tk.END)
            self.field_filter_entry.insert(0, FIELD_PLACEHOLDER)
            self.field_filter_entry.config(fg=THEME["text_dim"])

    def _get_active_module_filters(self):
        """Return list of checked module codes or None if none selected."""
        selected = [mod for mod, var in self.selected_modules.items() if var.get()]
        return selected if selected else None

    def select_all_modules(self):
        """Check all module filters."""
        for var in self.selected_modules.values():
            var.set(True)
        self.do_search()

    def clear_module_filters(self):
        """Uncheck all module filters."""
        for var in self.selected_modules.values():
            var.set(False)
        self.do_search()

    def reset_to_default(self):
        """
        Reset the tool to default mode:
        - Restore search placeholder
        - Uncheck all module filter checkboxes
        - Clear results list and details inspector
        """
        # 1. Reset search entry
        self.search_entry.delete(0, tk.END)
        self.search_entry.insert(0, SEARCH_PLACEHOLDER)
        self.search_entry.config(fg=THEME["text_dim"])

        # 2. Reset module checkboxes
        for var in self.selected_modules.values():
            var.set(False)

        # 3. Clear results treeview
        self.results_tree.delete(*self.results_tree.get_children())
        self.current_results = []
        self.results_count_lbl.config(text="Matching Tables (0)")
        self.match_type_badge.config(text="")

        # 4. Reset right detail pane
        self.current_table_info = None
        self.tbl_title_lbl.config(text="Select a table to view schema details")
        self.tbl_desc_lbl.config(text="Type a keyword or T-code above to search, or select any table to inspect fields and T-codes.")
        self.badge_module.config(text="MODULE: --")
        self.badge_package.config(text="PACKAGE: --")
        self.badge_fields.config(text="FIELDS: 0")
        self.badge_keys.config(text="KEYS: 0")

        # 5. Clear fields and T-codes tabs
        self.field_filter_entry.delete(0, tk.END)
        self.field_filter_entry.insert(0, FIELD_PLACEHOLDER)
        self.field_filter_entry.config(fg=THEME["text_dim"])
        self.fields_tree.delete(*self.fields_tree.get_children())
        self.tcodes_tree.delete(*self.tcodes_tree.get_children())
        self.sql_text.delete("1.0", tk.END)

        # 6. Reset status
        self.status_lbl.config(text="Reset to default mode | Ready")
        self.exec_time_lbl.config(text="Speed: <1ms")
        self.search_entry.focus()

    def do_search(self):
        """Execute the search with active query and module filters."""
        raw_query = self.search_entry.get().strip()
        if raw_query == SEARCH_PLACEHOLDER:
            query = ""
        else:
            query = raw_query

        active_modules = self._get_active_module_filters()

        if not query and not active_modules:
            # Nothing entered, prompt user
            self.results_tree.delete(*self.results_tree.get_children())
            self.results_count_lbl.config(text="Matching Tables (0)")
            self.match_type_badge.config(text="")
            self.status_lbl.config(text="Please input description, T-code, or select module filter")
            return

        if not query and active_modules:
            query = "table" # General search across selected modules

        t_start = time.perf_counter()
        res = self.finder.search(query, top_k=50, modules=active_modules)
        t_elapsed = (time.perf_counter() - t_start) * 1000.0

        self.current_results = res.get("results", [])
        match_type = res.get("match_type", "none").upper()

        # Update Match Type Badge
        type_labels = {
            "DIRECT_TABLE": "Exact Table Match",
            "DIRECT_TCODE": f"Direct T-Code: {res.get('tcode', '')}",
            "DIRECT_FIELD": "Exact Field Match",
            "BM25_SEARCH": "BM25 Ranked Search"
        }
        self.match_type_badge.config(text=type_labels.get(match_type, match_type))

        # Populate Results Treeview
        self.results_tree.delete(*self.results_tree.get_children())
        for r in self.current_results:
            tbl = r.get("table", "")
            mod = r.get("module", "")
            desc = r.get("description", "")
            self.results_tree.insert("", "end", iid=tbl, values=(tbl, mod, desc))

        # Update Count Label & Status
        filter_str = f" [Filtered: {', '.join(active_modules)}]" if active_modules else ""
        self.results_count_lbl.config(text=f"Matching Tables ({len(self.current_results)}){filter_str}")
        self.status_lbl.config(text=f"Query '{query}' returned {len(self.current_results)} tables")
        self.exec_time_lbl.config(text=f"⚡ {t_elapsed:.2f} ms")

        # Auto-select first result if available
        if self.current_results:
            first_tbl = self.current_results[0]["table"]
            self.results_tree.selection_set(first_tbl)
            self.load_table_details(first_tbl)

    def on_table_selected(self, event):
        """Handle user selecting a table from the results list."""
        selected_items = self.results_tree.selection()
        if not selected_items:
            return
        tbl_name = selected_items[0]
        self.load_table_details(tbl_name)

    def load_table_details(self, table_name):
        """Fetch and render full table schema and associated T-codes."""
        data = self.finder.get_full_table_info(table_name)
        if not data:
            return
        self.current_table_info = data
        tbl_info = data["table_info"]

        # Update Header Card
        self.tbl_title_lbl.config(text=f"{tbl_info['table']}  —  {tbl_info['description']}")
        
        mod_name = tbl_info["module"]
        dev_name = tbl_info["package"]
        f_count = tbl_info["field_count"]
        k_count = tbl_info["key_field_count"]

        self.badge_module.config(text=f"MODULE: {mod_name}")
        self.badge_package.config(text=f"PACKAGE: {dev_name}")
        self.badge_fields.config(text=f"FIELDS: {f_count}")
        self.badge_keys.config(text=f"KEYS: {k_count}")

        # Populate Fields
        self.filter_fields_view()

        # Populate T-Codes
        self.tcodes_tree.delete(*self.tcodes_tree.get_children())
        for tc in data.get("tcodes", []):
            self.tcodes_tree.insert(
                "", "end",
                values=(tc.get("tcode", ""), tc.get("description", ""), tc.get("module", ""), tc.get("devclass", ""), tc.get("pgmna", ""))
            )

        # Generate SQL Select Template
        field_names = [f["field_name"] for f in data.get("fields", [])]
        key_names = [f["field_name"] for f in data.get("fields", []) if f["is_key"]]
        
        sql = f"-- SAP SE16 Table Query Template for {tbl_info['table']}\n"
        sql += f"SELECT \n    " + ",\n    ".join(field_names[:12])
        if len(field_names) > 12:
            sql += f"\n    -- ... and {len(field_names) - 12} more fields"
        sql += f"\nFROM {tbl_info['table']}"
        if key_names:
            sql += f"\nWHERE {key_names[0]} = '1000'  -- Example filter"
        sql += ";\n"

        self.sql_text.delete("1.0", tk.END)
        self.sql_text.insert(tk.END, sql)

    def filter_fields_view(self):
        """Render fields filtered by the in-tab filter entry."""
        if not self.current_table_info:
            return

        raw_filter = self.field_filter_entry.get().strip().upper()
        filter_text = "" if raw_filter == FIELD_PLACEHOLDER.upper() else raw_filter

        self.fields_tree.delete(*self.fields_tree.get_children())

        for f in self.current_table_info.get("fields", []):
            fname = f.get("field_name", "")
            fdesc = f.get("description", "")
            felem = f.get("data_element", "")
            
            if filter_text:
                if filter_text not in fname.upper() and filter_text not in fdesc.upper() and filter_text not in felem.upper():
                    continue

            key_icon = "🔑" if f.get("is_key") else ""
            self.fields_tree.insert(
                "", "end",
                values=(
                    f.get("position", ""),
                    key_icon,
                    fname,
                    felem,
                    f.get("data_type", ""),
                    f.get("length", ""),
                    f.get("check_table", ""),
                    fdesc
                )
            )

    # ----------------------------------------------------
    # Clipboard & Export Actions
    # ----------------------------------------------------
    def copy_table_name(self):
        """Copy current table name to clipboard."""
        if self.current_table_info:
            tbl = self.current_table_info["table_info"]["table"]
            self.clipboard_clear()
            self.clipboard_append(tbl)
            messagebox.showinfo("Copied", f"Table '{tbl}' copied to clipboard!")

    def copy_fields_comma(self):
        """Copy all field names comma-separated (e.g. BUKRS, BELNR, GJAHR)."""
        if self.current_table_info:
            field_names = [f["field_name"] for f in self.current_table_info.get("fields", [])]
            text = ", ".join(field_names)
            self.clipboard_clear()
            self.clipboard_append(text)
            messagebox.showinfo("Copied", f"Copied {len(field_names)} fields (comma-separated) to clipboard!")

    def copy_fields_lines(self):
        """Copy all field names line-by-line (ideal for pasting into SAP GUI SE16N selection dialogs)."""
        if self.current_table_info:
            field_names = [f["field_name"] for f in self.current_table_info.get("fields", [])]
            text = "\n".join(field_names)
            self.clipboard_clear()
            self.clipboard_append(text)
            messagebox.showinfo("Copied", f"Copied {len(field_names)} fields (line-by-line) to clipboard for SAP GUI pasting!")

    def copy_key_fields(self):
        """Copy key field names to clipboard."""
        if self.current_table_info:
            keys = [f["field_name"] for f in self.current_table_info.get("fields", []) if f["is_key"]]
            text = ", ".join(keys)
            self.clipboard_clear()
            self.clipboard_append(text)
            messagebox.showinfo("Copied", f"Key fields: {text}")

    def copy_sql(self):
        """Copy generated SQL query to clipboard."""
        sql = self.sql_text.get("1.0", tk.END).strip()
        if sql:
            self.clipboard_clear()
            self.clipboard_append(sql)
            messagebox.showinfo("Copied", "SQL query copied to clipboard!")

    def export_fields_csv(self):
        """Export current table's field catalog to a CSV file."""
        if not self.current_table_info:
            return
        tbl_name = self.current_table_info["table_info"]["table"]
        fields = self.current_table_info.get("fields", [])
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
            initialfile=f"{tbl_name}_fields.csv"
        )
        if file_path:
            with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=["position", "field_name", "is_key", "data_element", "data_type", "length", "check_table", "description"])
                writer.writeheader()
                for row in fields:
                    writer.writerow({
                        "position": row.get("position"),
                        "field_name": row.get("field_name"),
                        "is_key": row.get("is_key"),
                        "data_element": row.get("data_element"),
                        "data_type": row.get("data_type"),
                        "length": row.get("length"),
                        "check_table": row.get("check_table"),
                        "description": row.get("description")
                    })
            messagebox.showinfo("Export Success", f"Exported {len(fields)} fields to {os.path.basename(file_path)}!")

if __name__ == "__main__":
    app = SAPDiscoveryApp()
    app.mainloop()
