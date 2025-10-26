from PyQt6.QtWidgets import QApplication
import sys
import xlrd
import openpyxl
import os
from datetime import datetime
from pyproj import Transformer
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QFileDialog,
    QLabel,
)
import os


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("S-JTSK to GPX Converter")
        self.setGeometry(100, 100, 800, 600)
        self.init_ui()

    def init_ui(self):
        central = QWidget()
        layout = QVBoxLayout()

        btn_layout = QHBoxLayout()
        self.open_btn = QPushButton("Open")
        self.save_btn = QPushButton("Save")
        self.open_path = QLineEdit()
        self.save_path = QLineEdit()
        self.open_path.setReadOnly(True)
        self.save_path.setReadOnly(True)
        btn_layout.addWidget(self.open_btn)
        btn_layout.addWidget(self.open_path)
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.save_path)
        layout.addLayout(btn_layout)

        self.table_original = QTableWidget()
        self.table_converted = QTableWidget()
        layout.addWidget(QLabel("Původní souřadnice"))
        layout.addWidget(self.table_original)
        layout.addWidget(QLabel("Souřadnice GPX"))
        layout.addWidget(self.table_converted)

        central.setLayout(layout)
        self.setCentralWidget(central)

        # Сигналы
        self.open_btn.clicked.connect(self.open_file)
        self.save_btn.clicked.connect(self.save_file)

        self.coords = []

    def open_file(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "Open XLS", "", "Excel Files (*.xls *.xlsx)"
        )
        if file:
            self.open_path.setText(file)
            self.coords = open_xls(file)
            self.populate_table(
                self.table_original,
                self.coords,
                ["Číslo", "Y", "X", "H", "Datum", "Čas"],
            )
            converted = []
            for row in self.coords:
                num, y, x, h, date, time = row
                lat, lon = convert_sjtsk_to_wgs(x, y)
                converted.append((num, lat, lon, h, date, time))
            self.populate_table(
                self.table_converted,
                converted,
                ["Číslo", "Latitude", "Longitude", "H", "Datum", "Čas"],
            )

    def save_file(self):
        file, _ = QFileDialog.getSaveFileName(self, "Save GPX", "", "GPX Files (*.gpx)")
        if file:
            self.save_path.setText(file)
            save_gpx(file, self.coords)

    def populate_table(self, table, data, headers):
        table.clear()
        table.setRowCount(len(data))
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)
        for row, vals in enumerate(data):
            for col, val in enumerate(vals):
                table.setItem(row, col, QTableWidgetItem(str(val)))


transformer = Transformer.from_crs("EPSG:2065", "EPSG:4979", always_xy=True)


def convert_sjtsk_to_wgs(x, y):
    lon, lat = transformer.transform(x, y)
    return (lat, lon)


def open_xls(path):
    coords = []
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        try:
            book = xlrd.open_workbook(path)
            sheet = book.sheet_by_index(0)
            for row_idx in range(sheet.nrows):
                row = [sheet.cell_value(row_idx, col) for col in range(6)]
                coords.append(tuple(row))
        except Exception as e:
            print(f"Chyba při čtení .xls: {e}")
            raise
    elif ext == ".xlsx":
        try:
            wb = openpyxl.load_workbook(path, read_only=True)
            sheet = wb.active
            if sheet is not None:
                for row in sheet.iter_rows(min_row=1, values_only=True):
                    if all(row[:6]):
                        coords.append(tuple(row[:6]))
            else:
                raise ValueError("Active sheet not found in the .xlsx file.")
        except Exception as e:
            print(f"Chyba při čtení .xlsx: {e}")
            raise
    else:
        raise ValueError(f"Unsupported file format: {ext}")
    return coords


def save_gpx(path, coords):

    with open(path, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write(
            '<gpx version="1.1" creator="S-JTSK Converter" xmlns="http://www.topografix.com/GPX/1/1">\n'
        )

        for num, y, x, h, date, time in coords:
            lat, lon = convert_sjtsk_to_wgs(x, y)
            name = format_name(date, time)
            f.write(f'  <wpt lat="{lat}" lon="{lon}">\n')
            f.write(f"    <ele>{h}</ele>\n")
            f.write(f"    <name>{name}</name>\n")
            f.write(f"    <extensions>\n")
            f.write(f"      <point_number>{name}</point_number>\n")
            f.write(f"    </extensions>\n")
            f.write("  </wpt>\n")

        f.write("  <trk>\n")
        f.write("    <name>S-JTSK Track</name>\n")
        f.write("    <trkseg>\n")
        for num, y, x, h, date, time in coords:
            lat, lon = convert_sjtsk_to_wgs(x, y)
            name = format_name(date, time)
            f.write(f'      <trkpt lat="{lat}" lon="{lon}">\n')
            f.write(f"        <ele>{h}</ele>\n")
            f.write(f"        <time>{date}T{time}Z</time>\n")
            f.write("        <extensions>\n")
            f.write(f"          <name>{name}</name>\n")
            f.write(f"          <point_number>{name}</point_number>\n")
            f.write("        </extensions>\n")
            f.write("      </trkpt>\n")
        f.write("    </trkseg>\n")
        f.write("  </trk>\n")
        f.write("</gpx>\n")


def format_name(date_val, time_val):
    from datetime import datetime, time

    if isinstance(date_val, datetime):
        date_short = date_val.strftime("%d.%m.%y")
    else:
        date_short = str(date_val)

    if isinstance(time_val, time) or hasattr(time_val, "strftime"):
        time_short = time_val.strftime("%H:%M")
    else:
        time_short = str(time_val)[:5]
    return f"{date_short} {time_short}"


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
