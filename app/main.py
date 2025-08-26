# app/main.py
import sys, os, math
import pandas as pd

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QComboBox, QSpinBox, QLineEdit,
    QFileDialog, QFormLayout, QTableWidget, QTableWidgetItem,
    QGridLayout, QGroupBox, QSizePolicy, QVBoxLayout, QHBoxLayout,
    QPushButton, QHeaderView
)
from PySide6.QtGui import QAction, QActionGroup, QPalette, QColor
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea
from PySide6.QtGui import QGuiApplication, Qt



# ---------------------------- data helpers ----------------------------

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
def load_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(os.path.join(DATA_DIR, name))

TIER_ORDER = {"Low": 0, "Entry": 1, "Mid": 2, "High": 3}
def tier_sort_key(v): return TIER_ORDER.get(str(v), 99)

# ---------------------------- core model ------------------------------

class Estimator:
    def __init__(self, cpus, gpus, mobos, psus, ram):
        self.cpus, self.gpus, self.mobos, self.psus, self.ram = cpus, gpus, mobos, psus, ram

    def _row(self, df, col, val):
        r = df[df[col] == val]
        return r.iloc[0] if not r.empty else None

    def cpu(self, name):   return self._row(self.cpus,  "CPU",      name)
    def gpu(self, name):   return self._row(self.gpus,  "GPU",      name)
    def mobo(self, name):  return self._row(self.mobos, "Mobo",     name)
    def psu(self, name):   return self._row(self.psus,  "PSUModel", name)

# ---------------------------- main window -----------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GPU Workstation Estimator — Dashboard")
        self.resize(1400, 900)

        # Load dataframes
        self.cpus  = load_csv("cpus.csv")
        self.gpus  = load_csv("gpus.csv")
        self.mobos = load_csv("mobos.csv")
        self.psus  = load_csv("psus.csv")
        self.ram   = load_csv("ram.csv")
        self.est = Estimator(self.cpus, self.gpus, self.mobos, self.psus, self.ram)

        # Shared UI state
        self._ui_ready = False

        # Shared labels/inputs referenced across panels
        self.lb_cpu_w = QLabel("0")
        self.lb_gpu_w = QLabel("0")
        self.lb_parts_total = QLabel("0")
        self.lb_capex = QLabel("0")

        self.ed_overhead = QSpinBox(); self.ed_overhead.setRange(0, 2000); self.ed_overhead.setValue(120)
        self.ed_eff = QLineEdit("0.92")
        self.ed_pue = QLineEdit("1.4")
        self.ed_tariff = QLineEdit("7.4")
        self.ed_hours = QSpinBox(); self.ed_hours.setRange(1, 24); self.ed_hours.setValue(8)

        self.ed_rate = QLineEdit("300")
        self.ed_util = QLineEdit("0.5")
        self.lb_it_w = QLabel("0"); self.lb_wall_kw = QLabel("0"); self.lb_fac_kw = QLabel("0")
        self.lb_kwh = QLabel("0"); self.lb_ebill = QLabel("0")
        self.lb_monthly_revenue = QLabel("0"); self.lb_monthly_opex = QLabel("0")
        self.lb_monthly_profit = QLabel("0"); self.lb_break_even = QLabel("-")

        # ------------ central layout (percent split via stretch) ------------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setCentralWidget(scroll)

        # A single page widget lives inside the scroll area
        page = QWidget()
        scroll.setWidget(page)

        # Main HBox on the page (keeps the 50/50 split)
        main = QHBoxLayout(page)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(10)

        # Left / Right columns (same as before)
        left_col  = QVBoxLayout(); left_col.setSpacing(10)
        right_col = QVBoxLayout(); right_col.setSpacing(10)

        left_container  = QWidget();  left_container.setLayout(left_col)
        right_container = QWidget(); right_container.setLayout(right_col)

        main.addWidget(left_container)
        main.addWidget(right_container)
        main.setStretch(0, 10)   # ~50%
        main.setStretch(1, 10)    # ~50%

        # build panels
        self.gb_cpu   = self.build_cpu_box()
        self.gb_gpu   = self.build_gpu_box()
        self.gb_power = self.build_power_box()

        self.gb_mobo    = self.build_mobo_box()
        right_stack     = self.build_right_thin_stack()  # Memory → Storage → PSU → Build cost
        self.gb_roi     = self.build_roi_box()
        
        # (unchanged) add your boxes:
        left_col.addWidget(self.gb_cpu)
        left_col.addWidget(self.gb_gpu)
        left_col.addWidget(self.gb_power, 1)

        right_col.addWidget(self.gb_mobo)
        right_col.addWidget(right_stack)
        right_col.addWidget(self.gb_roi, 1)
        
        # menus + theme
        self.make_menus()
        self.init_auto_theme()

        # live recalc connections (no buttons)
        self.ed_overhead.valueChanged.connect(self.update_prices)
        self.ed_eff.textChanged.connect(self.recalc_power)
        self.ed_pue.textChanged.connect(self.recalc_power)
        self.ed_tariff.textChanged.connect(self.recalc_power)
        self.ed_hours.valueChanged.connect(self.recalc_power)
        self.ed_rate.textChanged.connect(self.recalc_roi)
        self.ed_util.textChanged.connect(self.recalc_roi)

        # init data lists and calculations
        self._ui_ready = True
        self.refresh_all_lists()
        self.update_prices()
        self.equalize_top_heights()  # CPU & Motherboard equal height

    # ---------------------------- theme + menu ----------------------------

    def apply_theme(self, mode="dark"):
        pal = QPalette()

        if mode == "dark":
            # Explicit dark palette
            pal.setColor(QPalette.Window, QColor(30, 30, 30))
            pal.setColor(QPalette.WindowText, QColor(230, 230, 230))
            pal.setColor(QPalette.Base, QColor(25, 25, 25))
            pal.setColor(QPalette.AlternateBase, QColor(35, 35, 35))
            pal.setColor(QPalette.Text, QColor(230, 230, 230))
            pal.setColor(QPalette.Button, QColor(45, 45, 45))
            pal.setColor(QPalette.ButtonText, QColor(230, 230, 230))
            pal.setColor(QPalette.Highlight, QColor(56, 132, 255))
            pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))

            self.setStyleSheet("""
                QWidget { background: #1e1e1e; color: #e6e6e6; }
                QGroupBox { border: 1px solid #555; border-radius: 6px; margin-top: 10px; padding-top: 8px; }
                QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #d0d0d0; }
                QLineEdit, QComboBox, QSpinBox { background: #222; border: 1px solid #444; }
                QHeaderView::section { background: #2a2a2a; color: #e6e6e6; padding: 4px; border: 1px solid #3a3a3a; }
                QTableWidget::item { background: #222; }
            """)
        else:
            # Explicit light palette
            pal.setColor(QPalette.Window, QColor(242, 242, 247))      # app bg (light grey)
            pal.setColor(QPalette.WindowText, QColor(25, 25, 25))
            pal.setColor(QPalette.Base, QColor(255, 255, 255))        # input bg
            pal.setColor(QPalette.AlternateBase, QColor(248, 248, 248))
            pal.setColor(QPalette.Text, QColor(25, 25, 25))
            pal.setColor(QPalette.Button, QColor(255, 255, 255))
            pal.setColor(QPalette.ButtonText, QColor(25, 25, 25))
            pal.setColor(QPalette.Highlight, QColor(51, 153, 255))
            pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))

            self.setStyleSheet("""
                QWidget { background: #FFFFFF; color: #191919; }

                QGroupBox { 
                    background: #ffffff; 
                    border: 1px solid #d0d0d5; 
                    border-radius: 6px; 
                    margin-top: 10px; 
                    padding-top: 8px; 
                }
                QGroupBox::title { 
                    subcontrol-origin: margin; 
                    left: 10px; 
                    padding: 0 4px; 
                    color: #2b2b2b; 
                    font-weight: bold;
                }

                QLineEdit, QComboBox, QSpinBox {
                    background: #ffffff; 
                    border: 1px solid #c9c9cf; 
                    border-radius: 4px; 
                    padding: 3px; 
                }
                QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                    border: 1px solid #3399ff;
                    outline: none;
                }

                QHeaderView::section { 
                    background: #f0f0f3; 
                    color: #222; 
                    padding: 4px; 
                    border: 1px solid #d8d8de; 
                    font-weight: bold;
                }

                QTableWidget { 
                    background: #ffffff; 
                    gridline-color: #d8d8de; 
                }
                QTableWidget::item { 
                    background: #ffffff; 
                    selection-background-color: #3399ff; 
                    selection-color: #ffffff; 
                }

                QPushButton {
                    background: #ffffff; 
                    border: 1px solid #c9c9cf; 
                    border-radius: 4px; 
                    padding: 4px 8px;
                }
                QPushButton:hover {
                    background: #f9f9fb;
                }
                QPushButton:pressed {
                    background: #e6e6e9;
                }
            """)

        self.setPalette(pal)
        self._theme = mode
    
    def init_auto_theme(self):
        """Detect OS theme and follow changes (Qt 6+)."""
        hints = QGuiApplication.styleHints()
        try:
            scheme = hints.colorScheme()
            self.set_theme("dark" if scheme == Qt.ColorScheme.Dark else "light")
            # Follow live changes if available (Qt 6.5+)
            if hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(
                    lambda s: self.set_theme("dark" if s == Qt.ColorScheme.Dark else "light")
                )
        except Exception:
            # Fallback if API not present
            self.set_theme("dark")

    def set_theme(self, mode: str):
        """Apply theme and keep View menu checks in sync."""
        self.apply_theme(mode)
        if hasattr(self, "act_dark") and hasattr(self, "act_light"):
            if mode == "dark":
                self.act_dark.setChecked(True)
            else:
                self.act_light.setChecked(True)

    def make_menus(self):
        filem = self.menuBar().addMenu("File")
        act_export = QAction("Export BOM CSV", self); act_export.triggered.connect(self.export_bom)
        filem.addAction(act_export)

        view = self.menuBar().addMenu("View")
        grp = QActionGroup(self); grp.setExclusive(True)

        self.act_dark = QAction("Dark mode", self, checkable=True)
        self.act_light = QAction("Light mode", self, checkable=True)

        self.act_dark.setActionGroup(grp)
        self.act_light.setActionGroup(grp)

        self.act_dark.triggered.connect(lambda: self.set_theme("dark"))
        self.act_light.triggered.connect(lambda: self.set_theme("light"))

        view.addAction(self.act_dark)
        view.addAction(self.act_light)


    # ---------------------------- panel builders --------------------------

    def build_cpu_box(self):
        box = QGroupBox("CPU")
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        gl = QGridLayout(box)

        self.cpu_tier = QComboBox(); self.cpu_cat = QComboBox(); self.cb_cpu = QComboBox()
        self._fill_tier_cat(self.cpus, self.cpu_tier, self.cpu_cat)
        self.cpu_tier.currentIndexChanged.connect(self.refresh_cpu_list)
        self.cpu_cat.currentIndexChanged.connect(self.refresh_cpu_list)
        self.cb_cpu.currentIndexChanged.connect(self.on_cpu_changed)

        # separate-line CPU labels
        self.lb_cpu_specs = QLabel("")
        self.lb_cpu_tdp   = QLabel("0 W")
        self.lb_cpu_price = QLabel("0")

        gl.addWidget(QLabel("Tier"), 0, 0); gl.addWidget(self.cpu_tier, 0, 1)
        gl.addWidget(QLabel("Category"), 0, 2); gl.addWidget(self.cpu_cat, 0, 3)
        gl.addWidget(QLabel("Model"), 1, 0); gl.addWidget(self.cb_cpu, 1, 1, 1, 3)

        gl.addWidget(QLabel("Specs"), 2, 0); gl.addWidget(self.lb_cpu_specs, 2, 1, 1, 3)
        gl.addWidget(QLabel("TDP"), 3, 0); gl.addWidget(self.lb_cpu_tdp, 3, 1)
        gl.addWidget(QLabel("Price (₹)"), 4, 0); gl.addWidget(self.lb_cpu_price, 4, 1)
        return box

    def build_mobo_box(self):
        box = QGroupBox("Motherboard")
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        gl = QGridLayout(box)

        self.mobo_tier = QComboBox(); self.mobo_cat = QComboBox(); self.cb_mobo = QComboBox()
        self._fill_tier_cat(self.mobos, self.mobo_tier, self.mobo_cat)
        self.mobo_tier.currentIndexChanged.connect(self.refresh_mobo_list)
        self.mobo_cat.currentIndexChanged.connect(self.refresh_mobo_list)
        self.cb_mobo.currentIndexChanged.connect(self.on_mobo_changed)

        self.lb_mobo_chip = QLabel(""); self.lb_mobo_slots = QLabel("")
        self.lb_mobo_maxram = QLabel(""); self.lb_mobo_price = QLabel("0")

        gl.addWidget(QLabel("Tier"), 0, 0); gl.addWidget(self.mobo_tier, 0, 1)
        gl.addWidget(QLabel("Category"), 0, 2); gl.addWidget(self.mobo_cat, 0, 3)
        gl.addWidget(QLabel("Model"), 1, 0); gl.addWidget(self.cb_mobo, 1, 1, 1, 3)
        gl.addWidget(QLabel("Chipset / Socket"), 2, 0); gl.addWidget(self.lb_mobo_chip, 2, 1, 1, 3)
        gl.addWidget(QLabel("x16 slots / Max GPUs (2-slot / 3-slot)"), 3, 0); gl.addWidget(self.lb_mobo_slots, 3, 1, 1, 3)
        gl.addWidget(QLabel("Max RAM"), 4, 0); gl.addWidget(self.lb_mobo_maxram, 4, 1, 1, 3)
        gl.addWidget(QLabel("Motherboard Price (₹)"), 5, 0); gl.addWidget(self.lb_mobo_price, 5, 1, 1, 3)
        return box

    def build_gpu_box(self):
        box = QGroupBox("GPUs")
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        gl = QGridLayout(box)

        # filters + buttons
        self.gpu_tier = QComboBox(); self.gpu_cat = QComboBox()
        self._fill_tier_cat(self.gpus, self.gpu_tier, self.gpu_cat)
        self.gpu_tier.currentIndexChanged.connect(lambda: self.refresh_gpu_choices(call_update=True))
        self.gpu_cat.currentIndexChanged.connect(lambda: self.refresh_gpu_choices(call_update=True))

        btns = QHBoxLayout()
        self.btn_add_gpu = QPushButton("Add GPU")
        self.btn_rem_gpu = QPushButton("Remove last")
        self.btn_add_gpu.clicked.connect(self.add_gpu_row)
        self.btn_rem_gpu.clicked.connect(self.remove_last_gpu_row)
        btns.addWidget(self.btn_add_gpu); btns.addWidget(self.btn_rem_gpu); btns.addStretch(1)

        # table
        self.tbl = QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(["GPU", "Qty", "Width (slots)", "Subtotal (₹)"])
        self.tbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        header = self.tbl.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        fixed_h = 260
        self.tbl.setMinimumHeight(fixed_h); self.tbl.setMaximumHeight(fixed_h)

        # specs & totals area inside GPU box
        self.lb_gpu_spec_summary = QLabel("")   # multi-line summary
        self.lb_gpu_box_total    = QLabel("0")

        # capacity indicator (with color)
        self.lb_capacity = QLabel("GPU capacity used: 0 / 0")
        self.lb_capacity.setStyleSheet("color:#15803d;")

        # layout
        gl.addWidget(QLabel("Tier"), 0, 0); gl.addWidget(self.gpu_tier, 0, 1)
        gl.addWidget(QLabel("Category"), 0, 2); gl.addWidget(self.gpu_cat, 0, 3)
        gl.addLayout(btns, 0, 4, 1, 2)
        gl.addWidget(self.tbl, 1, 0, 1, 6)

        gl.addWidget(QLabel("GPU specs summary"), 2, 0, 1, 2)
        gl.addWidget(self.lb_gpu_spec_summary,   2, 2, 1, 4)

        gl.addWidget(QLabel("Total GPU cost (₹)"), 3, 0, 1, 2)
        gl.addWidget(self.lb_gpu_box_total,      3, 2, 1, 1)

        gl.addWidget(self.lb_capacity, 4, 0, 1, 6)

        # start with one row
        self.add_gpu_row()
        return box

    def build_power_box(self):
        box = QGroupBox("Operational Cost")
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        f = QFormLayout(box)
        f.addRow("CPU Power (W)", self.lb_cpu_w)
        f.addRow("GPU Power Total (W)", self.lb_gpu_w)
        f.addRow("Platform Overhead (W)", self.ed_overhead)
        f.addRow("PSU Efficiency (Gold~0.90, Plat~0.92)", self.ed_eff)
        f.addRow("Facility PUE", self.ed_pue)
        f.addRow("Electric Tariff (₹/kWh)", self.ed_tariff)
        f.addRow("Hours per day at load", self.ed_hours)
        f.addRow("Total Build Wattage (IT) (W)", self.lb_it_w)
        f.addRow("Wall Power (kW)", self.lb_wall_kw)
        f.addRow("Facility Power (kW)", self.lb_fac_kw)
        f.addRow("kWh per month", self.lb_kwh)
        f.addRow("Monthly Electricity Cost (₹)", self.lb_ebill)
        return box

    def build_roi_box(self):
        box = QGroupBox("Return on Investment")
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        f = QFormLayout(box)
        f.addRow("Hourly Rental Rate (₹/hr)", self.ed_rate)
        f.addRow("Utilization (0–1)", self.ed_util)
        f.addRow("CAPEX / Build Cost (₹)", self.lb_capex)
        f.addRow("Monthly Revenue (₹)", self.lb_monthly_revenue)
        f.addRow("Monthly OPEX (₹)", self.lb_monthly_opex)
        f.addRow("Monthly Profit (₹)", self.lb_monthly_profit)
        f.addRow("Break-even (months)", self.lb_break_even)
        return box

    def build_right_thin_stack(self):
        """Right column mid strip: Memory → Storage → PSU → Build cost."""
        cont = QWidget(); v = QVBoxLayout(cont); v.setContentsMargins(0,0,0,0); v.setSpacing(8)

        # Memory
        self.gb_ram = QGroupBox("Memory"); self.gb_ram.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        rl = QGridLayout(self.gb_ram)
        self.ram_tier = QComboBox(); self.ram_cat = QComboBox(); self.cb_ram = QComboBox(); self.lb_ram_price = QLabel("0")
        self._fill_tier_cat(self.ram, self.ram_tier, self.ram_cat)
        self.ram_tier.currentIndexChanged.connect(self.refresh_ram_list)
        self.ram_cat.currentIndexChanged.connect(self.refresh_ram_list)
        self.cb_ram.currentIndexChanged.connect(self.update_prices)
        rl.addWidget(QLabel("Tier"), 0, 0); rl.addWidget(self.ram_tier, 0, 1)
        rl.addWidget(QLabel("Category"), 0, 2); rl.addWidget(self.ram_cat, 0, 3)
        rl.addWidget(QLabel("Selection"), 1, 0); rl.addWidget(self.cb_ram, 1, 1, 1, 3)
        rl.addWidget(QLabel("Price (₹)"), 2, 0); rl.addWidget(self.lb_ram_price, 2, 1, 1, 3)

        # Storage
        self.gb_storage = QGroupBox("Storage"); self.gb_storage.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        st = QFormLayout(self.gb_storage)
        self.ed_nvme_tb = QSpinBox(); self.ed_nvme_tb.setRange(0,128); self.ed_nvme_tb.setValue(2); self.ed_nvme_tb.valueChanged.connect(self.update_prices)
        self.ed_nvme_rate = QSpinBox(); self.ed_nvme_rate.setRange(0,200000); self.ed_nvme_rate.setValue(7000); self.ed_nvme_rate.valueChanged.connect(self.update_prices)
        self.ed_hdd_tb = QSpinBox(); self.ed_hdd_tb.setRange(0,1024); self.ed_hdd_tb.setValue(8); self.ed_hdd_tb.valueChanged.connect(self.update_prices)
        self.ed_hdd_rate = QSpinBox(); self.ed_hdd_rate.setRange(0,200000); self.ed_hdd_rate.setValue(2000); self.ed_hdd_rate.valueChanged.connect(self.update_prices)
        st.addRow("NVMe Total (TB)", self.ed_nvme_tb)
        st.addRow("NVMe Cost (₹/TB)", self.ed_nvme_rate)
        st.addRow("HDD Total (TB)", self.ed_hdd_tb)
        st.addRow("HDD Cost (₹/TB)", self.ed_hdd_rate)

        # PSU
        self.gb_psu = QGroupBox("PSU"); self.gb_psu.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        pl = QGridLayout(self.gb_psu)
        self.psu_tier = QComboBox(); self.psu_cat = QComboBox(); self.cb_psu = QComboBox()
        self._fill_tier_cat(self.psus, self.psu_tier, self.psu_cat)
        self.psu_tier.currentIndexChanged.connect(self.refresh_psu_list)
        self.psu_cat.currentIndexChanged.connect(self.refresh_psu_list)
        self.cb_psu.currentIndexChanged.connect(self.update_prices)
        self.lb_psu_capacity = QLabel("0"); self.lb_psu_price = QLabel("0"); self.lb_psu_reco = QLabel("")
        pl.addWidget(QLabel("Tier"), 0, 0); pl.addWidget(self.psu_tier, 0, 1)
        pl.addWidget(QLabel("Category"), 0, 2); pl.addWidget(self.psu_cat, 0, 3)
        pl.addWidget(QLabel("Model"), 1, 0); pl.addWidget(self.cb_psu, 1, 1, 1, 3)
        pl.addWidget(QLabel("Capacity (W)"), 2, 0); pl.addWidget(self.lb_psu_capacity, 2, 1)
        pl.addWidget(QLabel("Price (₹)"), 2, 2); pl.addWidget(self.lb_psu_price, 2, 3)
        pl.addWidget(QLabel("Recommended PSU"), 3, 0); pl.addWidget(self.lb_psu_reco, 3, 1, 1, 3)

        # Build totals
        self.gb_totals = QGroupBox("Build cost"); self.gb_totals.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        tl = QFormLayout(self.gb_totals)
        self.lb_gpu_total = QLabel("0")
        tl.addRow("TOTAL BUILD COST (₹)", self.lb_parts_total)

        v.addWidget(self.gb_ram)
        v.addWidget(self.gb_storage)
        v.addWidget(self.gb_psu)
        v.addWidget(self.gb_totals)
        return cont

    # ---------------------------- list refreshers -------------------------

    def _fill_tier_cat(self, df, tier_cb: QComboBox, cat_cb: QComboBox):
        tiers = ["All"] + sorted(df["Tier"].dropna().unique(), key=tier_sort_key)
        cats  = ["All"] + sorted(df["Category"].dropna().unique())
        tier_cb.clear(); tier_cb.addItems(tiers)
        cat_cb.clear();  cat_cb.addItems(cats)

    def _filter_df(self, df, tier, cat, name_col):
        x = df
        if tier != "All": x = x[x["Tier"] == tier]
        if cat  != "All": x = x[x["Category"] == cat]
        return x.sort_values(["Tier", name_col],
                             key=lambda s: s.map(tier_sort_key) if s.name == "Tier" else s)

    def refresh_all_lists(self):
        self.refresh_cpu_list()
        self.refresh_mobo_list()
        self.refresh_ram_list()
        self.refresh_psu_list()
        self.refresh_gpu_choices()

    def refresh_cpu_list(self):
        df = self._filter_df(self.cpus, self.cpu_tier.currentText() or "All",
                             self.cpu_cat.currentText() or "All", "CPU")
        cur = self.cb_cpu.currentText() if self.cb_cpu.count() > 0 else ""
        self.cb_cpu.blockSignals(True); self.cb_cpu.clear(); self.cb_cpu.addItems(df["CPU"].tolist())
        if cur and (idx := self.cb_cpu.findText(cur)) >= 0: self.cb_cpu.setCurrentIndex(idx)
        self.cb_cpu.blockSignals(False)
        self.on_cpu_changed()

    def refresh_mobo_list(self):
        cpu = self.est.cpu(self.cb_cpu.currentText())
        if cpu is None: return
        df = self.mobos[self.mobos["Socket"].astype(str) == str(cpu["Socket"])]
        tier, cat = self.mobo_tier.currentText() or "All", self.mobo_cat.currentText() or "All"
        if tier != "All": df = df[df["Tier"] == tier]
        if cat  != "All": df = df[df["Category"] == cat]
        df = df.sort_values(["Tier", "Mobo"], key=lambda s: s.map(tier_sort_key) if s.name=="Tier" else s)
        cur = self.cb_mobo.currentText() if self.cb_mobo.count() > 0 else ""
        self.cb_mobo.blockSignals(True); self.cb_mobo.clear(); self.cb_mobo.addItems(df["Mobo"].tolist())
        if cur and (idx := self.cb_mobo.findText(cur)) >= 0: self.cb_mobo.setCurrentIndex(idx)
        self.cb_mobo.blockSignals(False)
        self.on_mobo_changed()

    def refresh_ram_list(self):
        mobo = self.est.mobo(self.cb_mobo.currentText())
        if mobo is None: return
        df = self.ram[(self.ram["MemType"] == mobo["MemType"]) &
                      (self.ram["Capacity_GB"] <= int(mobo["MaxRAM_GB"]))]
        tier, cat = self.ram_tier.currentText() or "All", self.ram_cat.currentText() or "All"
        if tier != "All": df = df[df["Tier"] == tier]
        if cat  != "All": df = df[df["Category"] == cat]
        df = df.sort_values(["Tier", "Capacity_GB"],
                            key=lambda s: s.map(tier_sort_key) if s.name == "Tier" else s)
        cur = self.cb_ram.currentText() if self.cb_ram.count() > 0 else ""
        self.cb_ram.blockSignals(True); self.cb_ram.clear()
        for _, r in df.iterrows():
            self.cb_ram.addItem(f'{int(r["Capacity_GB"])} GB', userData=int(r["RAMPrice_INR"]))
        if cur and (idx := self.cb_ram.findText(cur)) >= 0: self.cb_ram.setCurrentIndex(idx)
        elif self.cb_ram.count() > 0: self.cb_ram.setCurrentIndex(self.cb_ram.count()-1)
        self.cb_ram.blockSignals(False)
        self.update_prices()

    def refresh_psu_list(self):
        df = self._filter_df(self.psus, self.psu_tier.currentText() or "All",
                             self.psu_cat.currentText() or "All", "PSUModel")
        cur = self.cb_psu.currentText() if self.cb_psu.count() > 0 else ""
        self.cb_psu.blockSignals(True); self.cb_psu.clear(); self.cb_psu.addItems(df["PSUModel"].tolist())
        if cur and (idx := self.cb_psu.findText(cur)) >= 0: self.cb_psu.setCurrentIndex(idx)
        self.cb_psu.blockSignals(False)
        self.update_prices()

    def refresh_gpu_choices(self, call_update=False):
        df = self._filter_df(self.gpus, self.gpu_tier.currentText() or "All",
                             self.gpu_cat.currentText() or "All", "GPU")
        names = [""] + df["GPU"].tolist()
        for r in range(self.tbl.rowCount()):
            cb = self.tbl.cellWidget(r, 0)
            if not cb: continue
            cur = cb.currentText()
            cb.blockSignals(True); cb.clear(); cb.addItems(names)
            if cur and (idx := cb.findText(cur)) >= 0: cb.setCurrentIndex(idx)
            cb.blockSignals(False)
        if call_update:
            self.update_prices()

    # ---------------------------- GPU table helpers ----------------------

    def ensure_gpu_row_widgets(self, r):
        cb = self.tbl.cellWidget(r, 0)
        if cb is None:
            cb = QComboBox(); cb.addItem(""); cb.currentIndexChanged.connect(self.update_prices)
            self.tbl.setCellWidget(r, 0, cb)
        sp = self.tbl.cellWidget(r, 1)
        if sp is None:
            sp = QSpinBox(); sp.setRange(0, 8); sp.setValue(0); sp.valueChanged.connect(self.update_prices)
            self.tbl.setCellWidget(r, 1, sp)
        width = self.tbl.cellWidget(r, 2)
        if width is None:
            width = QLineEdit(); width.setReadOnly(True); self.tbl.setCellWidget(r, 2, width)
        if self.tbl.item(r, 3) is None:
            self.tbl.setItem(r, 3, QTableWidgetItem("0"))
        return cb, sp, width

    def add_gpu_row(self):
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        self.ensure_gpu_row_widgets(r)
        self.refresh_gpu_choices(call_update=False)
        self.update_prices()  # to refresh summary + totals
        self.tbl.scrollToBottom()

    def remove_last_gpu_row(self):
        r = self.tbl.rowCount()
        if r > 1:
            self.tbl.removeRow(r-1)
            self.update_prices()

    # ---------------------------- event handlers -------------------------

    def on_cpu_changed(self):
        cpu = self.est.cpu(self.cb_cpu.currentText())
        if cpu is not None:
            # Separate lines
            self.lb_cpu_specs.setText(
                f'Cores/Threads: {cpu["CoresThreads"]}\n'
                f'Socket: {cpu["Socket"]}\n'
                f'Max RAM: {cpu["MaxRAM"]}'
            )
            self.lb_cpu_tdp.setText(f'{cpu["TDP_W"]} W')
            self.lb_cpu_price.setText(f'{int(cpu["EstPrice_INR"]):,}')
        self.refresh_mobo_list()
        self.update_prices()
        self.equalize_top_heights()

    def on_mobo_changed(self):
        mobo = self.est.mobo(self.cb_mobo.currentText())
        if mobo is not None:
            self.lb_mobo_chip.setText(f'{mobo["Chipset"]} | {mobo["Socket"]}')
            self.lb_mobo_slots.setText(f'{int(mobo["x16_Slots"])} / {int(mobo["MaxGPU_2slot"])} (2-slot) / {int(mobo["MaxGPU_3slot"])} (3-slot)')
            self.lb_mobo_maxram.setText(f'{int(mobo["MaxRAM_GB"])} GB {mobo["MemType"]}')
            self.lb_mobo_price.setText(f'{int(mobo["MoboPrice_INR"]):,}')
        self.refresh_ram_list()
        self.update_prices()
        self.equalize_top_heights()

    # ---------------------------- calculations ---------------------------

    def auto_psu_reco(self, it_watts, eff=0.92, headroom=1.3):
        wall = it_watts / max(eff, 0.5)
        need = wall * headroom
        opts = self.psus.sort_values("Capacity_W")
        for _, r in opts.iterrows():
            if r["Capacity_W"] >= need:
                return int(r["Capacity_W"]), r["PSUModel"]
        return int(opts["Capacity_W"].max()), opts["PSUModel"].iloc[-1]

    def update_prices(self):
        if not self._ui_ready: return
        try:
            cpu = self.est.cpu(self.cb_cpu.currentText())
            if cpu is None: return
            cpu_price = int(cpu["EstPrice_INR"])
            cpu_tdp = float(cpu["TDP_W"])
            self.lb_cpu_w.setText(str(int(cpu_tdp)))

            mobo = self.est.mobo(self.cb_mobo.currentText())
            if mobo is None: return
            mobo_price = int(mobo["MoboPrice_INR"])

            # GPUs
            gpu_price_total = 0; gpu_watts_total = 0
            qty_sum = 0; any_3slot = False
            gpu_summary_lines = []
            aggregate = {}  # model -> qty

            for r in range(self.tbl.rowCount()):
                cb = self.tbl.cellWidget(r, 0); sp = self.tbl.cellWidget(r, 1); width = self.tbl.cellWidget(r, 2)
                if not cb or not sp or not width: continue
                name = cb.currentText().strip(); qty = sp.value(); item = self.tbl.item(r, 3)
                if name and qty > 0:
                    g = self.est.gpu(name)
                    if g is not None:
                        wslots = float(g["WidthSlots"]); width.setText(str(wslots))
                        subtotal = int(float(g["EstPrice_INR"]) * qty)
                        gpu_price_total += subtotal
                        gpu_watts_total += float(g["TDP_W"]) * qty
                        qty_sum += qty; any_3slot |= (wslots >= 3.0)
                        if item: item.setText(f"{subtotal:,}")
                        aggregate[name] = aggregate.get(name, 0) + qty
                else:
                    width.setText(""); item.setText("0")

            # Build GPU summary lines
            for name, q in aggregate.items():
                g = self.est.gpu(name)
                if g is None: continue
                vram = f'{int(g["VRAM_GB"])} GB' if "VRAM_GB" in g else "VRAM n/a"
                summ = f'{q}× {name} — {vram}, {int(g["TDP_W"])} W, {g["WidthSlots"]}-slot'
                gpu_summary_lines.append(summ)
            self.lb_gpu_spec_summary.setText("\n".join(gpu_summary_lines) if gpu_summary_lines else "—")

            # Capacity color indicator (no auto row resizing)
            cap = int(mobo["MaxGPU_3slot"] if any_3slot else mobo["MaxGPU_2slot"])
            self.lb_capacity.setText(f"GPU capacity used: {qty_sum} / {cap}")
            self.lb_capacity.setStyleSheet("color:#b00020; font-weight:600" if qty_sum>cap else "color:#15803d;")

            self.lb_gpu_box_total.setText(f"{int(gpu_price_total):,}")
            self.lb_gpu_total.setText(f"{int(gpu_price_total):,}")
            self.lb_gpu_w.setText(str(int(gpu_watts_total)))

            # PSU
            psu = self.est.psu(self.cb_psu.currentText())
            if psu is not None:
                self.lb_psu_capacity.setText(str(int(psu["Capacity_W"])))
                self.lb_psu_price.setText(f'{int(psu["EstPrice_INR"]):,}')

            # RAM & Storage
            ram_price = int(self.cb_ram.currentData() or 0)
            self.lb_ram_price.setText(f"{ram_price:,}")
            storage_cost = self.ed_nvme_tb.value()*self.ed_nvme_rate.value() + self.ed_hdd_tb.value()*self.ed_hdd_rate.value()

            # CAPEX
            parts_total = cpu_price + mobo_price + ram_price + int(gpu_price_total) + (int(psu["EstPrice_INR"]) if psu is not None else 0) + storage_cost
            self.lb_parts_total.setText(f"{int(parts_total):,}")
            self.lb_capex.setText(f"{int(parts_total):,}")

            # Power + PSU recommendation
            it = cpu_tdp + gpu_watts_total + float(self.ed_overhead.value())
            need_w, reco = self.auto_psu_reco(it, eff=float(self.ed_eff.text() or 0.92))
            self.lb_psu_reco.setText(f"{need_w} W → {reco}")
            if psu is not None and int(psu["Capacity_W"]) < need_w:
                self.lb_psu_reco.setStyleSheet("color:#b00020; font-weight:600")
            else:
                self.lb_psu_reco.setStyleSheet("color:#2563eb;")

            self.recalc_power()
            self.recalc_roi()
        except Exception as e:
            print("update error:", e)

    def recalc_power(self):
        """
        Compute operational power/cost from TOTAL BUILD WATTAGE.

        total_it_watts = CPU_TDP + sum(GPU_TDP*qty) + platform_overhead
        wall_kw        = (total_it_watts / PSU_efficiency) / 1000
        facility_kw    = wall_kw * PUE
        monthly_kwh    = facility_kw * hours_per_day * 30
        monthly_cost   = monthly_kwh * tariff
        """
        try:
            cpu_w = float(self.lb_cpu_w.text() or 0.0)
            gpu_w = float(self.lb_gpu_w.text() or 0.0)
            overhead = float(self.ed_overhead.value())

            eff = max(float(self.ed_eff.text() or 0.92), 0.5)  # clamp to avoid /0
            pue = max(float(self.ed_pue.text() or 1.4), 1.0)
            tariff = max(float(self.ed_tariff.text() or 7.4), 0.0)
            hours = max(float(self.ed_hours.value() or 8), 0.0)

            # --- TOTAL BUILD WATTAGE (IT LOAD) ---
            total_it_watts = cpu_w + gpu_w + overhead

            # Account for PSU efficiency and facility overhead
            wall_kw = (total_it_watts / eff) / 1000.0
            fac_kw  = wall_kw * pue
            kwh_mo  = fac_kw * hours * 30.0
            cost_mo = kwh_mo * tariff

            # Push to UI
            self.lb_it_w.setText(f"{int(round(total_it_watts))}")
            self.lb_wall_kw.setText(f"{wall_kw:.2f}")
            self.lb_fac_kw.setText(f"{fac_kw:.2f}")
            self.lb_kwh.setText(f"{int(round(kwh_mo))}")
            self.lb_ebill.setText(f"{int(round(cost_mo)):,}")
        except Exception as e:
            print("recalc_power error:", e)


    def recalc_roi(self):
        """
        ROI includes the operational electricity cost computed in recalc_power.
        monthly_revenue = rate * utilization * 24 * 30
        monthly_opex    = monthly_electricity_cost + fixed_overheads
        profit          = revenue - opex
        break_even_mo   = capex / profit
        """
        try:
            capex = float(self.lb_capex.text().replace(",", "") or 0.0)
            rate  = float(self.ed_rate.text() or 0.0)
            util  = float(self.ed_util.text() or 0.0)

            # Revenue from rentals
            monthly_revenue = rate * util * 24.0 * 30.0

            # Electricity bill from Operational Cost panel
            power_bill = float(self.lb_ebill.text().replace(",", "") or 0.0)

            # Any fixed overheads you want to keep (rent, internet, misc, etc.)
            fixed_overheads = 30000 + 3000 + 5000  # tweak as needed

            monthly_opex  = power_bill + fixed_overheads
            monthly_profit = monthly_revenue - monthly_opex
            if monthly_profit > 0:
                break_even = capex / monthly_profit
                be_text = f"{break_even:.1f}"
            else:
                be_text = "∞"

            # Push to UI
            self.lb_monthly_revenue.setText(f"{int(round(monthly_revenue)):,}")
            self.lb_monthly_opex.setText(f"{int(round(monthly_opex)):,}")
            self.lb_monthly_profit.setText(f"{int(round(monthly_profit)):,}")
            self.lb_break_even.setText(be_text)
        except Exception as e:
            print("recalc_roi error:", e)


    # ---------------------------- utilities ------------------------------

    def equalize_top_heights(self):
        """Force CPU and Motherboard boxes to have the same height."""
        h = max(
            self.gb_cpu.sizeHint().height(),
            self.gb_mobo.sizeHint().height(),
            180
        )
        for box in (self.gb_cpu, self.gb_mobo):
            box.setMinimumHeight(h)
            box.setMaximumHeight(h)

    def export_bom(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save BOM CSV", "bom.csv", "CSV (*.csv)")
        if not path: return
        cpu = self.est.cpu(self.cb_cpu.currentText())
        mobo = self.est.mobo(self.cb_mobo.currentText())
        rows = [
            ["CPU", cpu["CPU"], 1, int(cpu["EstPrice_INR"])],
            ["Motherboard", mobo["Mobo"], 1, int(mobo["MoboPrice_INR"])],
            ["RAM", self.cb_ram.currentText(), 1, int(self.cb_ram.currentData() or 0)],
        ]
        for r in range(self.tbl.rowCount()):
            cb = self.tbl.cellWidget(r, 0); sp = self.tbl.cellWidget(r, 1)
            if not cb or not sp: continue
            name = cb.currentText().strip(); qty = sp.value()
            if name and qty > 0:
                price = int(self.est.gpu(name)["EstPrice_INR"])
                rows.append(["GPU", name, qty, price * qty])
        rows += [
            ["NVMe (TB)", self.ed_nvme_tb.value(), 1, self.ed_nvme_tb.value() * self.ed_nvme_rate.value()],
            ["HDD (TB)",  self.ed_hdd_tb.value(), 1, self.ed_hdd_tb.value() * self.ed_hdd_rate.value()],
        ]
        psu = self.est.psu(self.cb_psu.currentText())
        if psu is not None: rows.append(["PSU", psu["PSUModel"], 1, int(psu["EstPrice_INR"])])
        total = sum(r[-1] for r in rows); rows.append(["TOTAL", "", "", total])

        import csv
        with open(path, "w", newline="") as f:
            w = csv.writer(f); w.writerow(["Category", "Item", "Qty", "Price_INR"]); w.writerows(rows)

# ---------------------------- app bootstrap ----------------------------

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow(); w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
