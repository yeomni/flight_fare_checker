from __future__ import annotations

import os
import threading
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import messagebox, ttk
from typing import Optional

from .api import FlightQuote, FlightSearchError, FlightSegment, TequilaClient

DATE_FMT = "%Y-%m-%d"


class FlightFareApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("ICN 최저가 항공권 검색기")
        self.root.geometry("720x600")
        self.root.resizable(False, False)

        today = datetime.today()
        default_to = today + timedelta(days=30)

        self.destination_var = tk.StringVar()
        self.date_from_var = tk.StringVar(value=today.strftime(DATE_FMT))
        self.date_to_var = tk.StringVar(value=default_to.strftime(DATE_FMT))
        self.return_from_var = tk.StringVar()
        self.return_to_var = tk.StringVar()
        self.adults_var = tk.StringVar(value="1")
        self.max_stopovers_var = tk.StringVar()
        self.currency_var = tk.StringVar(value="KRW")
        self.api_key_var = tk.StringVar(value=os.environ.get("TEQUILA_API_KEY", ""))
        self.status_var = tk.StringVar(value="준비 완료")

        self._build_layout()

    def _build_layout(self) -> None:
        form_frame = ttk.Frame(self.root, padding="12")
        form_frame.pack(fill="x")

        self._add_labeled_entry(form_frame, "도착지 (IATA 코드)", self.destination_var, row=0, col=0)
        self._add_labeled_entry(form_frame, "출발 시작일 (YYYY-MM-DD)", self.date_from_var, row=0, col=1)
        self._add_labeled_entry(form_frame, "출발 종료일 (YYYY-MM-DD)", self.date_to_var, row=1, col=1)
        self._add_labeled_entry(form_frame, "귀국 시작일 (선택)", self.return_from_var, row=1, col=0)
        self._add_labeled_entry(form_frame, "귀국 종료일 (선택)", self.return_to_var, row=2, col=0)
        self._add_labeled_entry(form_frame, "성인 승객 수", self.adults_var, row=2, col=1)
        self._add_labeled_entry(form_frame, "최대 경유 횟수 (선택)", self.max_stopovers_var, row=3, col=0)
        self._add_labeled_entry(form_frame, "통화", self.currency_var, row=3, col=1)
        self._add_labeled_entry(form_frame, "Tequila API 키 (선택)", self.api_key_var, row=4, col=0, colspan=2, width=60)

        button_frame = ttk.Frame(self.root, padding="12")
        button_frame.pack(fill="x")

        self.search_button = ttk.Button(button_frame, text="최저가 검색", command=self._on_search)
        self.search_button.pack(side="left")

        ttk.Button(button_frame, text="종료", command=self.root.destroy).pack(side="right")

        status_frame = ttk.Frame(self.root, padding="12")
        status_frame.pack(fill="x")

        ttk.Label(status_frame, text="상태:").pack(side="left")
        ttk.Label(status_frame, textvariable=self.status_var).pack(side="left", padx=(4, 0))

        result_frame = ttk.LabelFrame(self.root, text="검색 결과", padding="12")
        result_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.result_text = tk.Text(result_frame, wrap="word", height=20, state="disabled")
        self.result_text.pack(fill="both", expand=True)

    @staticmethod
    def _add_labeled_entry(
        parent: ttk.Frame,
        label: str,
        text_var: tk.StringVar,
        *,
        row: int,
        col: int,
        colspan: int = 1,
        width: int = 24,
    ) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=col, padx=6, pady=6, sticky="ew", columnspan=colspan)
        parent.grid_columnconfigure(col, weight=1)

        ttk.Label(frame, text=label).pack(anchor="w")
        entry = ttk.Entry(frame, textvariable=text_var, width=width)
        entry.pack(fill="x", expand=True)

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)

    def _on_search(self) -> None:
        try:
            request = self._build_request()
        except ValueError as exc:
            messagebox.showerror("입력 오류", str(exc))
            return

        self._set_status("검색 중입니다. 잠시만 기다려주세요…")
        self.search_button.config(state="disabled")
        self._clear_results()

        thread = threading.Thread(target=self._perform_search, args=(request,), daemon=True)
        thread.start()

    def _build_request(self) -> dict:
        destination = self.destination_var.get().strip().upper()
        if not destination:
            raise ValueError("도착지 공항 코드를 입력해주세요. (예: NRT, JFK)")

        date_from = self._parse_date(self.date_from_var.get(), required=True)
        date_to = self._parse_date(
            self.date_to_var.get(),
            required=False,
            fallback=date_from + timedelta(days=30),
        )
        if date_from > date_to:
            raise ValueError("출발 종료일은 시작일보다 빠를 수 없습니다.")

        return_from = self._parse_date(self.return_from_var.get(), required=False)
        return_to = self._parse_date(self.return_to_var.get(), required=False)
        if (return_from and not return_to) or (return_to and not return_from):
            raise ValueError("왕복 검색 시 귀국 시작일과 종료일을 모두 입력해주세요.")
        if return_from and return_to and return_from > return_to:
            raise ValueError("귀국 종료일은 시작일보다 빠를 수 없습니다.")

        try:
            adults = int(self.adults_var.get())
            if adults < 1:
                raise ValueError
        except ValueError as exc:
            raise ValueError("성인 승객 수는 1 이상의 정수여야 합니다.") from exc

        max_stopovers_value = self.max_stopovers_var.get().strip()
        max_stopovers: Optional[int]
        if max_stopovers_value:
            try:
                max_stopovers = int(max_stopovers_value)
                if max_stopovers < 0:
                    raise ValueError
            except ValueError as exc:
                raise ValueError("최대 경유 횟수는 0 이상의 정수여야 합니다.") from exc
        else:
            max_stopovers = None

        currency = self.currency_var.get().strip().upper() or "KRW"
        api_key = self.api_key_var.get().strip() or None

        return {
            "destination": destination,
            "date_from": date_from,
            "date_to": date_to,
            "return_from": return_from,
            "return_to": return_to,
            "adults": adults,
            "max_stopovers": max_stopovers,
            "currency": currency,
            "api_key": api_key,
        }

    @staticmethod
    def _parse_date(value: str, *, required: bool, fallback: Optional[datetime] = None) -> Optional[datetime]:
        trimmed = value.strip()
        if not trimmed:
            if required:
                raise ValueError("필수 날짜 항목이 누락되었습니다.")
            return fallback
        try:
            return datetime.strptime(trimmed, DATE_FMT)
        except ValueError as exc:
            raise ValueError(f"잘못된 날짜 형식입니다: {trimmed}. YYYY-MM-DD 형태여야 합니다.") from exc

    def _perform_search(self, request: dict) -> None:
        try:
            client = TequilaClient(api_key=request["api_key"], currency=request["currency"])
            quote = client.find_cheapest(
                destination=request["destination"],
                date_from=request["date_from"],
                date_to=request["date_to"],
                return_from=request["return_from"],
                return_to=request["return_to"],
                adults=request["adults"],
                max_stopovers=request["max_stopovers"],
            )
        except FlightSearchError as exc:
            self.root.after(0, lambda: self._show_error(str(exc)))
            return
        except Exception as exc:  # pylint: disable=broad-except
            self.root.after(0, lambda: self._show_error(f"예상치 못한 오류가 발생했습니다: {exc}"))
            return

        self.root.after(0, lambda: self._show_quote(quote, request))

    def _show_error(self, message: str) -> None:
        self._set_status("오류 발생")
        self.search_button.config(state="normal")
        messagebox.showerror("오류", message)

    def _show_quote(self, quote: Optional[FlightQuote], request: dict) -> None:
        self.search_button.config(state="normal")
        if not quote:
            self._set_status("검색 완료 (결과 없음)")
            self._set_results("조건에 맞는 항공권을 찾지 못했습니다.")
            return

        self._set_status("검색 완료")

        lines = [
            "=== 최저가 항공권 ===",
            f"도착지: {request['destination']}",
            f"총액: {quote.price:,.0f} {quote.currency}",
            f"탑승객: 성인 {request['adults']}명",
        ]
        if request["max_stopovers"] is not None:
            lines.append(f"최대 경유 횟수: {request['max_stopovers']}")
        if request["return_from"] and request["return_to"]:
            lines.append(
                f"왕복 기간: {request['return_from'].strftime(DATE_FMT)} ~ {request['return_to'].strftime(DATE_FMT)}"
            )

        if quote.deep_link:
            lines.append(f"예약 링크: {quote.deep_link}")

        lines.append("\n[여정]")
        for idx, segment in enumerate(quote.route, start=1):
            lines.append(self._format_segment(idx, segment))

        self._set_results("\n".join(lines))

    def _clear_results(self) -> None:
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", tk.END)
        self.result_text.configure(state="disabled")

    def _set_results(self, text: str) -> None:
        self.result_text.configure(state="normal")
        self.result_text.delete("1.0", tk.END)
        self.result_text.insert(tk.END, text)
        self.result_text.configure(state="disabled")

    @staticmethod
    def _format_segment(index: int, segment: FlightSegment) -> str:
        dep = segment.departure.strftime("%Y-%m-%d %H:%M")
        arr = segment.arrival.strftime("%Y-%m-%d %H:%M")
        return (
            f"{index}. {segment.origin} -> {segment.destination} "
            f"({dep} ~ {arr}) / 항공편: {segment.flight_no} ({segment.airline})"
        )


def main() -> None:
    root = tk.Tk()
    app = FlightFareApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
