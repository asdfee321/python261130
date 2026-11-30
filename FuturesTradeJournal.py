import csv
import math
import os
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import messagebox, ttk


PRODUCTS = {
    "마이크로 나스닥 (MNQ)": ("MNQ", 2.0),
    "미니 나스닥 (NQ)": ("NQ", 20.0),
}
CSV_FIELDS = (
    "buy_date",
    "sell_date",
    "product",
    "quantity",
    "buy_point",
    "sell_point",
)


class FuturesTradeJournal:
    def __init__(self, root):
        self.root = root
        self.root.title("나스닥 선물 매매 일지")
        self.root.geometry("1100x760")
        self.root.minsize(850, 620)

        self.storage_path = Path(__file__).with_name("futures_trades.csv")
        self.records = []
        self.storage_ready = True
        self.build_ui()
        try:
            self.load_records()
        except (OSError, ValueError, KeyError) as error:
            self.records = []
            self.storage_ready = False
            self.add_button.configure(state="disabled")
            messagebox.showerror(
                "일지 불러오기 오류",
                "저장된 거래 내역을 불러오지 못했습니다.\n{}".format(error),
                parent=self.root,
            )
        self.refresh_display()

    def build_ui(self):
        main = ttk.Frame(self.root, padding=14)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)
        main.rowconfigure(2, weight=1)

        form = ttk.LabelFrame(main, text="거래 입력", padding=12)
        form.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        for column in range(4):
            form.columnconfigure(column, weight=1)

        today = date.today().isoformat()
        self.buy_date_var = tk.StringVar(value=today)
        self.buy_point_var = tk.StringVar()
        self.quantity_var = tk.StringVar(value="1")
        self.product_var = tk.StringVar(value="마이크로 나스닥 (MNQ)")
        self.sell_date_var = tk.StringVar()
        self.sell_point_var = tk.StringVar()
        self.preview_var = tk.StringVar(value="예상 손익: -")

        self.add_field(form, "매수일 (YYYY-MM-DD)", self.buy_date_var, 0, 0)
        self.add_field(form, "매수 포인트", self.buy_point_var, 0, 1)
        self.add_field(form, "매수 수량 (계약)", self.quantity_var, 0, 2)

        ttk.Label(form, text="상품 종류").grid(row=0, column=3, sticky="w", padx=6)
        self.product_combo = ttk.Combobox(
            form,
            textvariable=self.product_var,
            values=list(PRODUCTS),
            state="readonly",
        )
        self.product_combo.grid(row=1, column=3, sticky="ew", padx=6, pady=(3, 10))
        self.product_combo.bind("<<ComboboxSelected>>", self.update_preview)

        self.add_field(form, "매도일 (YYYY-MM-DD)", self.sell_date_var, 2, 0)
        self.add_field(form, "매도 포인트", self.sell_point_var, 2, 1)
        for variable in (
            self.buy_point_var,
            self.sell_date_var,
            self.sell_point_var,
            self.quantity_var,
        ):
            variable.trace_add("write", self.update_preview)

        actions = ttk.Frame(form)
        actions.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(3, 0))
        ttk.Label(actions, textvariable=self.preview_var).pack(side="left")
        ttk.Label(
            actions, text="수수료·슬리피지 제외", foreground="#64748b"
        ).pack(side="left", padx=(12, 0))
        self.add_button = ttk.Button(
            actions, text="매수 내역 추가", command=self.add_trade
        )
        self.add_button.pack(side="right")
        self.close_button = ttk.Button(
            actions,
            text="선택 내역 매도 처리",
            command=self.close_selected_trade,
            state="disabled",
        )
        self.close_button.pack(side="right", padx=(0, 8))

        graph_frame = ttk.LabelFrame(main, text="매수·매도 포인트 그래프", padding=6)
        graph_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        graph_frame.rowconfigure(0, weight=1)
        graph_frame.columnconfigure(0, weight=1)
        self.graph = tk.Canvas(
            graph_frame, background="white", highlightthickness=0, height=280
        )
        self.graph.grid(row=0, column=0, sticky="nsew")
        self.graph.bind("<Configure>", lambda _event: self.draw_graph())

        table_frame = ttk.LabelFrame(main, text="거래 내역", padding=6)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        columns = (
            "buy_date",
            "sell_date",
            "product",
            "quantity",
            "buy_point",
            "sell_point",
            "status",
            "profit",
        )
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=7)
        headings = {
            "buy_date": "매수일",
            "sell_date": "매도일",
            "product": "상품",
            "quantity": "수량",
            "buy_point": "매수 포인트",
            "sell_point": "매도 포인트",
            "status": "상태",
            "profit": "손익 (USD)",
        }
        widths = {
            "buy_date": 105,
            "sell_date": 105,
            "product": 90,
            "quantity": 65,
            "buy_point": 110,
            "sell_point": 110,
            "status": 75,
            "profit": 120,
        }
        for column in columns:
            self.table.heading(column, text=headings[column])
            self.table.column(column, width=widths[column], anchor="center")
        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.bind("<<TreeviewSelect>>", self.on_table_selection)
        self.table.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

    @staticmethod
    def add_field(parent, label, variable, row, column):
        ttk.Label(parent, text=label).grid(
            row=row, column=column, sticky="w", padx=6
        )
        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row + 1, column=column, sticky="ew", padx=6, pady=(3, 10))

    def update_preview(self, *_args):
        try:
            sell_date_text = self.sell_date_var.get().strip()
            sell_point_text = self.sell_point_var.get().strip()
            if not sell_date_text and not sell_point_text:
                self.preview_var.set("미청산: 매도 정보 입력 후 손익 계산")
                return
            if not sell_date_text or not sell_point_text:
                raise ValueError
            quantity = int(self.quantity_var.get())
            buy_point = float(self.buy_point_var.get())
            sell_point = float(sell_point_text)
            product_code, point_value = PRODUCTS[self.product_var.get()]
            if (
                quantity <= 0
                or not math.isfinite(buy_point)
                or not math.isfinite(sell_point)
            ):
                raise ValueError
            profit = (sell_point - buy_point) * quantity * point_value
            self.preview_var.set(
                "예상 손익 ({}): {:+,.2f} USD".format(product_code, profit)
            )
        except (ValueError, KeyError):
            self.preview_var.set("예상 손익: -")

    def parse_form(self):
        buy_date = datetime.strptime(self.buy_date_var.get().strip(), "%Y-%m-%d").date()
        quantity = int(self.quantity_var.get().strip())
        buy_point = float(self.buy_point_var.get().strip())
        if quantity <= 0:
            raise ValueError("매수 수량은 1 이상의 정수로 입력해 주세요.")
        if not math.isfinite(buy_point) or buy_point < 0:
            raise ValueError("매수 포인트는 0 이상의 숫자로 입력해 주세요.")

        sell_date_text = self.sell_date_var.get().strip()
        sell_point_text = self.sell_point_var.get().strip()
        if bool(sell_date_text) != bool(sell_point_text):
            raise ValueError("매도일과 매도 포인트를 모두 입력하거나 둘 다 비워 주세요.")

        sell_date = None
        sell_point = None
        profit = None
        if sell_date_text:
            sell_date = datetime.strptime(sell_date_text, "%Y-%m-%d").date()
            sell_point = float(sell_point_text)
            if sell_date < buy_date:
                raise ValueError("매도일은 매수일보다 빠를 수 없습니다.")
            if not math.isfinite(sell_point) or sell_point < 0:
                raise ValueError("매도 포인트는 0 이상의 숫자로 입력해 주세요.")

        product_code, point_value = PRODUCTS[self.product_var.get()]
        if sell_point is not None:
            profit = (sell_point - buy_point) * quantity * point_value
        return {
            "buy_date": buy_date,
            "sell_date": sell_date,
            "product": product_code,
            "quantity": quantity,
            "buy_point": buy_point,
            "sell_point": sell_point,
            "profit": profit,
        }

    def add_trade(self):
        if not self.storage_ready:
            return
        try:
            record = self.parse_form()
        except (ValueError, KeyError) as error:
            messagebox.showerror(
                "입력 확인", str(error) or "입력값을 확인해 주세요.", parent=self.root
            )
            return

        updated_records = self.records + [record]
        try:
            self.save_records(updated_records)
        except OSError as error:
            messagebox.showerror(
                "저장 오류",
                "거래 내역을 저장하지 못했습니다.\n{}".format(error),
                parent=self.root,
            )
            return

        self.records = updated_records
        self.refresh_display()
        self.buy_point_var.set("")
        self.sell_date_var.set("")
        self.sell_point_var.set("")
        self.update_preview()

    def close_selected_trade(self):
        if not self.storage_ready:
            return
        selection = self.table.selection()
        if not selection:
            messagebox.showerror(
                "거래 선택",
                "매도 처리할 미청산 거래를 먼저 선택해 주세요.",
                parent=self.root,
            )
            return

        index = int(selection[0])
        record = self.records[index]
        if record["sell_date"] is not None:
            messagebox.showerror(
                "이미 매도된 거래",
                "선택한 거래는 이미 매도 처리되었습니다.",
                parent=self.root,
            )
            return

        sell_date_text = self.sell_date_var.get().strip()
        sell_point_text = self.sell_point_var.get().strip()
        if not sell_date_text or not sell_point_text:
            messagebox.showerror(
                "매도 정보 확인",
                "매도일과 매도 포인트를 입력해 주세요.",
                parent=self.root,
            )
            return

        try:
            sell_date = datetime.strptime(
                sell_date_text, "%Y-%m-%d"
            ).date()
            sell_point = float(sell_point_text)
            if sell_date < record["buy_date"]:
                raise ValueError("매도일은 매수일보다 빠를 수 없습니다.")
            if not math.isfinite(sell_point) or sell_point < 0:
                raise ValueError("매도 포인트는 0 이상의 숫자로 입력해 주세요.")
        except ValueError as error:
            messagebox.showerror(
                "매도 정보 확인",
                str(error) or "매도일과 매도 포인트를 입력해 주세요.",
                parent=self.root,
            )
            return

        point_value = 2.0 if record["product"] == "MNQ" else 20.0
        updated_records = [dict(item) for item in self.records]
        updated_records[index].update(
            {
                "sell_date": sell_date,
                "sell_point": sell_point,
                "profit": (
                    sell_point - record["buy_point"]
                ) * record["quantity"] * point_value,
            }
        )
        try:
            self.save_records(updated_records)
        except OSError as error:
            messagebox.showerror(
                "저장 오류",
                "매도 내역을 저장하지 못했습니다.\n{}".format(error),
                parent=self.root,
            )
            return

        self.records = updated_records
        self.refresh_display()
        self.sell_point_var.set("")
        self.update_preview()

    def on_table_selection(self, _event=None):
        selection = self.table.selection()
        if not selection:
            self.close_button.configure(state="disabled")
            return
        index = int(selection[0])
        is_open = self.records[index]["sell_date"] is None
        self.close_button.configure(state="normal" if is_open else "disabled")

    def load_records(self):
        if not self.storage_path.exists():
            return
        with self.storage_path.open("r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != list(CSV_FIELDS):
                raise ValueError("CSV 파일의 열 구성이 올바르지 않습니다.")
            for line_number, row in enumerate(reader, start=2):
                try:
                    buy_date = datetime.strptime(row["buy_date"], "%Y-%m-%d").date()
                    sell_date_text = row["sell_date"].strip()
                    sell_point_text = row["sell_point"].strip()
                    if bool(sell_date_text) != bool(sell_point_text):
                        raise ValueError
                    sell_date = (
                        datetime.strptime(sell_date_text, "%Y-%m-%d").date()
                        if sell_date_text
                        else None
                    )
                    product = row["product"]
                    quantity = int(row["quantity"])
                    buy_point = float(row["buy_point"])
                    sell_point = float(sell_point_text) if sell_point_text else None
                    if product not in ("MNQ", "NQ") or quantity <= 0:
                        raise ValueError
                    if (
                        not math.isfinite(buy_point)
                        or buy_point < 0
                        or (
                            sell_date is not None
                            and (
                                sell_date < buy_date
                                or not math.isfinite(sell_point)
                                or sell_point < 0
                            )
                        )
                    ):
                        raise ValueError
                except (TypeError, ValueError, KeyError) as error:
                    raise ValueError(
                        "{}행의 거래 데이터가 올바르지 않습니다.".format(line_number)
                    ) from error
                point_value = 2.0 if product == "MNQ" else 20.0
                self.records.append(
                    {
                        "buy_date": buy_date,
                        "sell_date": sell_date,
                        "product": product,
                        "quantity": quantity,
                        "buy_point": buy_point,
                        "sell_point": sell_point,
                        "profit": (
                            (sell_point - buy_point) * quantity * point_value
                            if sell_point is not None
                            else None
                        ),
                    }
                )

    def save_records(self, records):
        temporary_path = self.storage_path.with_name(self.storage_path.name + ".tmp")
        try:
            with temporary_path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
                writer.writeheader()
                for record in records:
                    writer.writerow(
                        {
                            "buy_date": record["buy_date"].isoformat(),
                            "sell_date": (
                                record["sell_date"].isoformat()
                                if record["sell_date"] is not None
                                else ""
                            ),
                            "product": record["product"],
                            "quantity": record["quantity"],
                            "buy_point": record["buy_point"],
                            "sell_point": (
                                record["sell_point"]
                                if record["sell_point"] is not None
                                else ""
                            ),
                        }
                    )
            os.replace(temporary_path, self.storage_path)
        finally:
            if temporary_path.exists():
                temporary_path.unlink()

    def refresh_display(self):
        for item in self.table.get_children():
            self.table.delete(item)
        for index, record in enumerate(self.records):
            is_closed = record["sell_date"] is not None
            self.table.insert(
                "",
                "end",
                iid=str(index),
                values=(
                    record["buy_date"].isoformat(),
                    record["sell_date"].isoformat() if is_closed else "",
                    record["product"],
                    record["quantity"],
                    "{:,.2f}".format(record["buy_point"]),
                    "{:,.2f}".format(record["sell_point"]) if is_closed else "",
                    "청산" if is_closed else "미청산",
                    "{:+,.2f}".format(record["profit"]) if is_closed else "미청산",
                ),
            )
        self.on_table_selection()
        self.draw_graph()

    def draw_graph(self):
        canvas = self.graph
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 100 or height < 100:
            return
        closed_records = [
            record for record in self.records if record["sell_date"] is not None
        ]
        if not closed_records:
            canvas.create_text(
                width // 2,
                height // 2,
                text="매도 완료된 거래가 추가되면 그래프가 표시됩니다.",
                fill="#64748b",
                font=("Arial", 11),
            )
            return

        left, right, top, bottom = 68, width - 24, 28, height - 42
        dates = [
            item
            for record in closed_records
            for item in (record["buy_date"], record["sell_date"])
        ]
        points = [
            item
            for record in closed_records
            for item in (record["buy_point"], record["sell_point"])
        ]
        min_day = min(item.toordinal() for item in dates)
        max_day = max(item.toordinal() for item in dates)
        if min_day == max_day:
            min_day -= 0.5
            max_day += 0.5
        min_point = min(points)
        max_point = max(points)
        point_padding = max((max_point - min_point) * 0.08, 1.0)
        min_point -= point_padding
        max_point += point_padding

        def x_position(day_number):
            return left + (day_number - min_day) / (max_day - min_day) * (right - left)

        def y_position(point):
            return bottom - (point - min_point) / (max_point - min_point) * (
                bottom - top
            )

        for tick in range(5):
            fraction = tick / 4
            y = bottom - fraction * (bottom - top)
            value = min_point + fraction * (max_point - min_point)
            canvas.create_line(left, y, right, y, fill="#e2e8f0")
            canvas.create_text(
                left - 8,
                y,
                text="{:,.1f}".format(value),
                anchor="e",
                fill="#475569",
                font=("Arial", 8),
            )

        for tick in range(5):
            fraction = tick / 4
            day_number = min_day + fraction * (max_day - min_day)
            x = left + fraction * (right - left)
            label = date.fromordinal(int(round(day_number))).strftime("%Y-%m-%d")
            canvas.create_line(x, top, x, bottom, fill="#f1f5f9")
            canvas.create_text(
                x,
                bottom + 17,
                text=label,
                fill="#475569",
                font=("Arial", 8),
            )

        for record in closed_records:
            buy_x = x_position(record["buy_date"].toordinal())
            sell_x = x_position(record["sell_date"].toordinal())
            buy_y = y_position(record["buy_point"])
            sell_y = y_position(record["sell_point"])
            color = "#16a34a" if record["profit"] > 0 else "#dc2626"
            if record["profit"] == 0:
                color = "#64748b"
            canvas.create_line(buy_x, buy_y, sell_x, sell_y, fill=color, width=2)
            canvas.create_oval(
                buy_x - 5, buy_y - 5, buy_x + 5, buy_y + 5,
                fill="#2563eb", outline="white",
            )
            canvas.create_rectangle(
                sell_x - 5, sell_y - 5, sell_x + 5, sell_y + 5,
                fill="#f97316", outline="white",
            )

        canvas.create_line(left, top, left, bottom, fill="#64748b")
        canvas.create_line(left, bottom, right, bottom, fill="#64748b")
        canvas.create_oval(12, 8, 20, 16, fill="#2563eb", outline="")
        canvas.create_text(25, 12, text="매수", anchor="w", fill="#334155", font=("Arial", 8))
        canvas.create_rectangle(68, 8, 76, 16, fill="#f97316", outline="")
        canvas.create_text(81, 12, text="매도", anchor="w", fill="#334155", font=("Arial", 8))
        canvas.create_line(122, 12, 138, 12, fill="#16a34a", width=2)
        canvas.create_text(143, 12, text="수익", anchor="w", fill="#334155", font=("Arial", 8))
        canvas.create_line(180, 12, 196, 12, fill="#dc2626", width=2)
        canvas.create_text(201, 12, text="손실", anchor="w", fill="#334155", font=("Arial", 8))


def main():
    root = tk.Tk()
    FuturesTradeJournal(root)
    root.mainloop()


if __name__ == "__main__":
    main()
