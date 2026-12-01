import calendar
import csv
import math
import os
import sys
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


class DatePicker(ttk.Frame):
    def __init__(self, parent, variable):
        super().__init__(parent)
        self.variable = variable
        self.popup = None
        self.month = date.today().replace(day=1)
        self._updating = False
        self._last_digits = self.extract_digits(variable.get())

        self.entry = ttk.Entry(self, textvariable=variable)
        self.entry.pack(side="left", fill="x", expand=True)
        ttk.Button(self, text="달력", width=4, command=self.show_calendar).pack(
            side="left", padx=(4, 0)
        )
        self.variable.trace_add("write", self.normalize_date)

    @staticmethod
    def extract_digits(value):
        return "".join(character for character in value if "0" <= character <= "9")

    def normalize_date(self, *_args):
        if self._updating:
            return
        raw_value = self.variable.get()
        digits = self.extract_digits(raw_value)
        if len(digits) > 8:
            digits = self._last_digits
        if len(digits) == 8:
            formatted = "{}-{}-{}".format(digits[:4], digits[4:6], digits[6:])
        else:
            formatted = digits

        self._last_digits = digits
        if raw_value != formatted:
            self._updating = True
            try:
                self.variable.set(formatted)
            finally:
                self._updating = False
            if len(digits) == 8:
                self.entry.after_idle(lambda: self.entry.icursor(tk.END))

    def show_calendar(self):
        if self.popup is not None and self.popup.winfo_exists():
            self.popup.lift()
            return
        try:
            selected = datetime.strptime(self.variable.get(), "%Y-%m-%d").date()
            self.month = selected.replace(day=1)
        except ValueError:
            self.month = date.today().replace(day=1)

        self.popup = tk.Toplevel(self.winfo_toplevel())
        self.popup.title("날짜 선택")
        self.popup.resizable(False, False)
        self.popup.transient(self.winfo_toplevel())
        self.popup.protocol("WM_DELETE_WINDOW", self.close_calendar)
        self.draw_calendar()
        self.popup.update_idletasks()

        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        if y + self.popup.winfo_reqheight() > self.popup.winfo_screenheight():
            y = self.winfo_rooty() - self.popup.winfo_reqheight()
        x = min(x, self.popup.winfo_screenwidth() - self.popup.winfo_reqwidth())
        self.popup.geometry("+{}+{}".format(max(0, x), max(0, y)))
        self.popup.grab_set()

    def draw_calendar(self):
        for child in self.popup.winfo_children():
            child.destroy()

        header = ttk.Frame(self.popup, padding=(8, 8, 8, 4))
        header.pack(fill="x")
        ttk.Button(
            header, text="<", width=3, command=lambda: self.change_month(-1)
        ).pack(side="left")
        ttk.Label(
            header,
            text="{}년 {}월".format(self.month.year, self.month.month),
            anchor="center",
        ).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(
            header, text=">", width=3, command=lambda: self.change_month(1)
        ).pack(side="right")

        grid = ttk.Frame(self.popup, padding=(8, 0, 8, 8))
        grid.pack()
        for column, weekday in enumerate(("월", "화", "수", "목", "금", "토", "일")):
            ttk.Label(grid, text=weekday, width=4, anchor="center").grid(
                row=0, column=column, pady=(0, 4)
            )
        for week_index, week in enumerate(
            calendar.monthcalendar(self.month.year, self.month.month), start=1
        ):
            for column, day_number in enumerate(week):
                if day_number:
                    ttk.Button(
                        grid,
                        text=str(day_number),
                        width=4,
                        command=lambda day=day_number: self.choose_date(day),
                    ).grid(row=week_index, column=column, padx=1, pady=1)
                else:
                    ttk.Label(grid, text="", width=4).grid(
                        row=week_index, column=column, padx=1, pady=1
                    )

    def change_month(self, offset):
        month_index = self.month.year * 12 + self.month.month - 1 + offset
        year, month_index = divmod(month_index, 12)
        self.month = date(year, month_index + 1, 1)
        self.draw_calendar()

    def choose_date(self, day_number):
        self.variable.set(
            date(self.month.year, self.month.month, day_number).isoformat()
        )
        self.close_calendar()

    def close_calendar(self):
        if self.popup is not None:
            popup = self.popup
            self.popup = None
            popup.destroy()


class FuturesTradeJournal:
    def __init__(self, root):
        self.root = root
        self.root.title("나스닥 선물 매매 일지")
        self.root.geometry("1100x760")
        self.root.minsize(850, 620)

        storage_directory = (
            Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).parent
        )
        self.storage_path = storage_directory / "futures_trades.csv"
        self.records = []
        self.checked_trade_ids = set()
        self.editing_index = None
        self.storage_ready = True
        self.build_ui()
        try:
            self.load_records()
        except (OSError, ValueError, KeyError) as error:
            self.records = []
            self.storage_ready = False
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
        self.form_frame = form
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

        self.buy_date_picker = self.add_field(
            form, "매수일 (8자리 입력/달력)", self.buy_date_var, 0, 0, date_picker=True
        )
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

        self.sell_date_picker = self.add_field(
            form, "매도일 (8자리 입력/달력)", self.sell_date_var, 2, 0, date_picker=True
        )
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
            actions,
            text="수수료·슬리피지 제외 · 체크 거래에 같은 매도정보 일괄 적용",
            foreground="#64748b",
        ).pack(side="left", padx=(12, 0))
        button_frame = ttk.Frame(actions)
        button_frame.pack(side="right")
        self.add_button = ttk.Button(
            button_frame, text="매수 내역 추가", command=self.add_trade
        )
        self.add_button.pack(side="left", padx=(0, 6))
        self.save_edit_button = ttk.Button(
            button_frame,
            text="저장",
            command=self.save_trade_edit,
            state="disabled",
        )
        self.save_edit_button.pack(side="left", padx=(0, 6))
        self.delete_button = ttk.Button(
            button_frame,
            text="삭제",
            command=self.delete_editing_trade,
            state="disabled",
        )
        self.delete_button.pack(side="left", padx=(0, 6))
        self.close_button = ttk.Button(
            button_frame,
            text="체크 거래 매도 처리",
            command=self.close_selected_trade,
            state="disabled",
        )
        self.close_button.pack(side="left")

        graph_frame = ttk.LabelFrame(
            main, text="매수일별 매수·매도 포인트 (점 표시)", padding=6
        )
        graph_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 12))
        graph_frame.rowconfigure(0, weight=1)
        graph_frame.columnconfigure(0, weight=1)
        self.graph = tk.Canvas(
            graph_frame, background="white", highlightthickness=0, height=280
        )
        self.graph.grid(row=0, column=0, sticky="nsew")
        self.graph.bind("<Configure>", lambda _event: self.draw_graph())

        table_frame = ttk.LabelFrame(
            main,
            text="거래 내역 (체크: 매도 일괄 처리 / 더블클릭: 거래 수정)",
            padding=6,
        )
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        columns = (
            "check",
            "buy_date",
            "sell_date",
            "product",
            "quantity",
            "buy_point",
            "sell_point",
            "status",
            "profit",
        )
        style = ttk.Style(self.root)
        style.configure(
            "Trade.Treeview",
            background="#ffffff",
            fieldbackground="#ffffff",
            foreground="#0f172a",
        )
        style.map(
            "Trade.Treeview",
            background=[("selected", "#dbeafe")],
            foreground=[("selected", "#0f172a")],
        )
        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=7,
            style="Trade.Treeview",
        )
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
            "check": 48,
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
            if column == "check":
                self.table.heading(
                    column, text="[ ]", command=self.toggle_all_trades
                )
            else:
                self.table.heading(column, text=headings[column])
            self.table.column(
                column,
                width=widths[column],
                anchor="center",
                stretch=column != "check",
            )
        self.table.tag_configure("editing", background="#2563eb", foreground="#ffffff")
        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.bind("<<TreeviewSelect>>", self.on_table_selection)
        self.table.bind("<Button-1>", self.on_table_click)
        self.table.bind("<Double-1>", self.on_table_double_click)
        self.table.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.root.bind_all("<Button-1>", self.cancel_edit_on_click_away, add="+")

    @staticmethod
    def add_field(parent, label, variable, row, column, date_picker=False):
        ttk.Label(parent, text=label).grid(
            row=row, column=column, sticky="w", padx=6
        )
        entry = DatePicker(parent, variable) if date_picker else ttk.Entry(
            parent, textvariable=variable
        )
        entry.grid(row=row + 1, column=column, sticky="ew", padx=6, pady=(3, 10))
        return entry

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

    def parse_buy_fields(self):
        buy_date = datetime.strptime(self.buy_date_var.get().strip(), "%Y-%m-%d").date()
        quantity = int(self.quantity_var.get().strip())
        buy_point = float(self.buy_point_var.get().strip())
        if quantity <= 0:
            raise ValueError("매수 수량은 1 이상의 정수로 입력해 주세요.")
        if not math.isfinite(buy_point) or buy_point < 0:
            raise ValueError("매수 포인트는 0 이상의 숫자로 입력해 주세요.")
        product_code, point_value = PRODUCTS[self.product_var.get()]
        return {
            "buy_date": buy_date,
            "product": product_code,
            "quantity": quantity,
            "buy_point": buy_point,
            "point_value": point_value,
        }

    def parse_form(self):
        buy_info = self.parse_buy_fields()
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
            if sell_date < buy_info["buy_date"]:
                raise ValueError("매도일은 매수일보다 빠를 수 없습니다.")
            if not math.isfinite(sell_point) or sell_point < 0:
                raise ValueError("매도 포인트는 0 이상의 숫자로 입력해 주세요.")

        if sell_point is not None:
            profit = (
                (sell_point - buy_info["buy_point"])
                * buy_info["quantity"]
                * buy_info["point_value"]
            )
        return {
            "buy_date": buy_info["buy_date"],
            "sell_date": sell_date,
            "product": buy_info["product"],
            "quantity": buy_info["quantity"],
            "buy_point": buy_info["buy_point"],
            "sell_point": sell_point,
            "profit": profit,
        }

    def add_trade(self):
        if not self.storage_ready or self.editing_index is not None:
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
        if self.editing_index is not None:
            return
        open_indices = [
            int(trade_id)
            for trade_id in self.checked_trade_ids
            if self.records[int(trade_id)]["sell_date"] is None
        ]
        if not open_indices:
            messagebox.showerror(
                "거래 선택",
                "매도 처리할 미청산 거래를 체크해 주세요.",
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
            if any(
                sell_date < self.records[index]["buy_date"]
                for index in open_indices
            ):
                raise ValueError("매도일은 체크된 거래의 매수일보다 빠를 수 없습니다.")
            if not math.isfinite(sell_point) or sell_point < 0:
                raise ValueError("매도 포인트는 0 이상의 숫자로 입력해 주세요.")
        except ValueError as error:
            messagebox.showerror(
                "매도 정보 확인",
                str(error) or "매도일과 매도 포인트를 입력해 주세요.",
                parent=self.root,
            )
            return

        updated_records = [dict(item) for item in self.records]
        for index in open_indices:
            record = updated_records[index]
            point_value = 2.0 if record["product"] == "MNQ" else 20.0
            record.update(
                {
                    "sell_date": sell_date,
                    "sell_point": sell_point,
                    "profit": (
                        (sell_point - record["buy_point"])
                        * record["quantity"]
                        * point_value
                    ),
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
        self.checked_trade_ids.difference_update(str(index) for index in open_indices)
        self.refresh_display()
        self.sell_date_var.set("")
        self.sell_point_var.set("")
        self.update_preview()

    def begin_buy_edit(self, trade_id):
        if not self.storage_ready:
            return
        if self.editing_index is not None:
            if int(trade_id) == self.editing_index:
                return
            self.cancel_buy_edit()

        self.editing_index = int(trade_id)
        record = self.records[self.editing_index]
        self.table.item(str(self.editing_index), tags=("editing",))
        selection = self.table.selection()
        if selection:
            self.table.selection_remove(*selection)
        self.buy_date_var.set(record["buy_date"].isoformat())
        self.buy_point_var.set(str(record["buy_point"]))
        self.quantity_var.set(str(record["quantity"]))
        self.sell_date_var.set(
            record["sell_date"].isoformat() if record["sell_date"] is not None else ""
        )
        self.sell_point_var.set(
            str(record["sell_point"]) if record["sell_point"] is not None else ""
        )
        product_name = next(
            name for name, details in PRODUCTS.items() if details[0] == record["product"]
        )
        self.product_var.set(product_name)
        self.update_preview()
        self.update_action_states()

    def save_trade_edit(self):
        if not self.storage_ready or self.editing_index is None:
            return
        try:
            trade_info = self.parse_form()
        except (ValueError, KeyError) as error:
            messagebox.showerror(
                "거래정보 확인",
                str(error) or "거래정보를 확인해 주세요.",
                parent=self.root,
            )
            return

        updated_records = [dict(item) for item in self.records]
        record = updated_records[self.editing_index]
        record.update(trade_info)
        try:
            self.save_records(updated_records)
        except OSError as error:
            messagebox.showerror(
                "저장 오류",
                "거래정보를 저장하지 못했습니다.\n{}".format(error),
                parent=self.root,
            )
            return

        self.records = updated_records
        self.editing_index = None
        self.refresh_display()
        self.reset_buy_form()

    def delete_editing_trade(self):
        if not self.storage_ready:
            return
        was_editing = self.editing_index is not None
        if was_editing:
            deleted_indices = {self.editing_index}
            confirmation = "{} 매수 내역을 삭제할까요?".format(
                self.records[self.editing_index]["buy_date"].isoformat()
            )
        else:
            deleted_indices = {int(trade_id) for trade_id in self.checked_trade_ids}
            if not deleted_indices:
                return
            confirmation = "체크한 거래 {}건을 모두 삭제할까요?".format(
                len(deleted_indices)
            )
        confirmed = messagebox.askyesno(
            "거래 삭제 확인",
            confirmation + " 삭제 후에는 복구할 수 없습니다.",
            parent=self.root,
        )
        if not confirmed:
            return

        updated_records = [
            dict(item)
            for index, item in enumerate(self.records)
            if index not in deleted_indices
        ]
        updated_checked_ids = set()
        for trade_id in self.checked_trade_ids:
            old_index = int(trade_id)
            if old_index in deleted_indices:
                continue
            removed_before = sum(index < old_index for index in deleted_indices)
            new_index = old_index - removed_before
            updated_checked_ids.add(str(new_index))
        try:
            self.save_records(updated_records)
        except OSError as error:
            messagebox.showerror(
                "저장 오류",
                "거래 내역을 삭제하지 못했습니다.\n{}".format(error),
                parent=self.root,
            )
            return

        self.records = updated_records
        self.checked_trade_ids = updated_checked_ids
        self.editing_index = None
        if was_editing:
            self.reset_buy_form()
        self.refresh_display()

    def cancel_buy_edit(self):
        if self.editing_index is None:
            return
        trade_id = str(self.editing_index)
        if self.table.exists(trade_id):
            self.table.item(trade_id, tags=())
        self.editing_index = None
        self.reset_buy_form()
        self.update_action_states()

    def reset_buy_form(self):
        self.buy_date_var.set(date.today().isoformat())
        self.buy_point_var.set("")
        self.quantity_var.set("1")
        self.product_var.set("마이크로 나스닥 (MNQ)")
        self.sell_date_var.set("")
        self.sell_point_var.set("")
        self.update_preview()

    def on_table_click(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        if self.table.identify_column(event.x) != "#1":
            return
        trade_id = self.table.identify_row(event.y)
        if not trade_id:
            return
        if (
            self.editing_index is not None
            and trade_id != str(self.editing_index)
        ):
            self.cancel_buy_edit()
        self.table.selection_set(trade_id)
        if trade_id in self.checked_trade_ids:
            self.checked_trade_ids.remove(trade_id)
        else:
            self.checked_trade_ids.add(trade_id)
        self.table.set(
            trade_id,
            "check",
            "[x]" if trade_id in self.checked_trade_ids else "[ ]",
        )
        self.update_check_header()
        self.update_action_states()
        return "break"

    def on_table_double_click(self, event):
        if self.table.identify_region(event.x, event.y) != "cell":
            return
        if self.table.identify_column(event.x) == "#1":
            return
        trade_id = self.table.identify_row(event.y)
        if not trade_id:
            return
        self.begin_buy_edit(trade_id)
        return "break"

    def toggle_all_trades(self):
        trade_ids = {str(index) for index in range(len(self.records))}
        if not trade_ids:
            return
        if trade_ids.issubset(self.checked_trade_ids):
            self.checked_trade_ids.difference_update(trade_ids)
        else:
            self.checked_trade_ids.update(trade_ids)
        for trade_id in trade_ids:
            self.table.set(
                trade_id,
                "check",
                "[x]" if trade_id in self.checked_trade_ids else "[ ]",
            )
        self.update_check_header()
        self.update_action_states()

    def update_check_header(self):
        trade_ids = {str(index) for index in range(len(self.records))}
        selected_count = len(trade_ids.intersection(self.checked_trade_ids))
        if trade_ids and selected_count == len(trade_ids):
            label = "[x]"
        elif selected_count:
            label = "[-]"
        else:
            label = "[ ]"
        self.table.heading("check", text=label)

    def on_table_selection(self, _event=None):
        selection = self.table.selection()
        if self.editing_index is not None and selection:
            editing_id = str(self.editing_index)
            if selection[0] != editing_id:
                self.cancel_buy_edit()
            else:
                self.table.selection_remove(*selection)
        self.update_action_states()

    def cancel_edit_on_click_away(self, event):
        if self.editing_index is None:
            return
        if self.is_widget_descendant(event.widget, self.form_frame):
            return
        if self.is_widget_descendant(event.widget, self.table):
            if self.table.identify_region(event.x, event.y) == "cell":
                return
        try:
            if event.widget.winfo_toplevel() is not self.root:
                return
        except tk.TclError:
            return
        self.cancel_buy_edit()

    @staticmethod
    def is_widget_descendant(widget, ancestor):
        current = widget
        while current is not None:
            if current == ancestor:
                return True
            current = getattr(current, "master", None)
        return False

    def update_action_states(self):
        if not self.storage_ready:
            for button in (
                self.add_button,
                self.save_edit_button,
                self.delete_button,
                self.close_button,
            ):
                button.configure(state="disabled")
            return

        is_editing = self.editing_index is not None
        has_checked_trade = bool(self.checked_trade_ids)
        has_checked_open_trade = any(
            self.records[int(trade_id)]["sell_date"] is None
            for trade_id in self.checked_trade_ids
        )
        self.add_button.configure(state="disabled" if is_editing else "normal")
        self.save_edit_button.configure(state="normal" if is_editing else "disabled")
        self.delete_button.configure(
            text="삭제",
            state="normal" if is_editing or has_checked_trade else "disabled",
        )
        self.close_button.configure(
            state="normal" if has_checked_open_trade and not is_editing else "disabled"
        )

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
        valid_ids = {str(index) for index in range(len(self.records))}
        self.checked_trade_ids.intersection_update(valid_ids)
        for item in self.table.get_children():
            self.table.delete(item)
        for index, record in enumerate(self.records):
            is_closed = record["sell_date"] is not None
            trade_id = str(index)
            self.table.insert(
                "",
                "end",
                iid=trade_id,
                tags=("editing",) if index == self.editing_index else (),
                values=(
                    "[x]" if trade_id in self.checked_trade_ids else "[ ]",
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
        self.update_check_header()
        self.update_action_states()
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
            record["buy_date"] for record in closed_records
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
            buy_y = y_position(record["buy_point"])
            sell_y = y_position(record["sell_point"])
            canvas.create_oval(
                buy_x - 5, buy_y - 5, buy_x + 5, buy_y + 5,
                fill="#2563eb", outline="white",
            )
            canvas.create_oval(
                buy_x - 5, sell_y - 5, buy_x + 5, sell_y + 5,
                fill="#f97316", outline="white",
            )

        canvas.create_line(left, top, left, bottom, fill="#64748b")
        canvas.create_line(left, bottom, right, bottom, fill="#64748b")
        canvas.create_oval(122, 8, 130, 16, fill="#2563eb", outline="")
        canvas.create_text(135, 12, text="매수 포인트", anchor="w", fill="#334155", font=("Arial", 8))
        canvas.create_oval(212, 8, 220, 16, fill="#f97316", outline="")
        canvas.create_text(225, 12, text="매도 포인트", anchor="w", fill="#334155", font=("Arial", 8))


def main():
    root = tk.Tk()
    FuturesTradeJournal(root)
    root.mainloop()


if __name__ == "__main__":
    main()
