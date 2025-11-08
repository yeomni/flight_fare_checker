from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from typing import Optional

from .api import FlightSearchError, TequilaClient

DATE_FMT = "%Y-%m-%d"


def _parse_date(value: Optional[str], fallback: Optional[datetime] = None) -> datetime:
    if value:
        try:
            return datetime.strptime(value, DATE_FMT)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(
                f"날짜 형식이 올바르지 않습니다 ({value!r}). YYYY-MM-DD 형태여야 합니다."
            ) from exc
    if fallback:
        return fallback
    raise argparse.ArgumentTypeError("필수 날짜 인자가 누락되었습니다.")


def _format_datetime(value: datetime) -> str:
    if value.tzinfo is not None:
        local_value = value.astimezone()
        return local_value.strftime("%Y-%m-%d %H:%M %Z")
    return value.strftime("%Y-%m-%d %H:%M")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="ICN(인천) 출발 최저가 항공권 검색기 (Tequila API 기반)",
    )
    parser.add_argument(
        "destination",
        help="도착지 공항 IATA 코드 (예: NRT, JFK, LAX)",
    )
    parser.add_argument(
        "--date-from",
        help="출발 가능 시작일 (YYYY-MM-DD). 기본값은 오늘.",
    )
    parser.add_argument(
        "--date-to",
        help="출발 가능 종료일 (YYYY-MM-DD). 기본값은 시작일 + 30일.",
    )
    parser.add_argument(
        "--return-from",
        help="귀국 가능 시작일 (YYYY-MM-DD). 왕복 조회 시 사용.",
    )
    parser.add_argument(
        "--return-to",
        help="귀국 가능 종료일 (YYYY-MM-DD). 왕복 조회 시 사용.",
    )
    parser.add_argument(
        "--adults",
        type=int,
        default=1,
        help="성인 승객 수 (기본값: 1)",
    )
    parser.add_argument(
        "--max-stopovers",
        type=int,
        help="최대 경유 횟수. 직항만 원할 경우 0으로 설정.",
    )
    parser.add_argument(
        "--currency",
        default="KRW",
        help="표시 통화 (기본값: KRW)",
    )
    parser.add_argument(
        "--api-key",
        help="Tequila API 키. 미지정 시 TEQUILA_API_KEY 환경 변수를 사용.",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    today = datetime.today()
    date_from = _parse_date(args.date_from, fallback=today)
    default_to = (date_from + timedelta(days=30))
    date_to = _parse_date(args.date_to, fallback=default_to)

    if date_from > date_to:
        parser.error("출발 종료일은 시작일보다 빠를 수 없습니다.")

    return_from = _parse_date(args.return_from) if args.return_from else None
    return_to = _parse_date(args.return_to) if args.return_to else None

    if (return_from and not return_to) or (return_to and not return_from):
        parser.error("왕복 조회 시 --return-from과 --return-to를 모두 지정해야 합니다.")

    if return_from and return_to and return_from > return_to:
        parser.error("귀국 종료일은 시작일보다 빠를 수 없습니다.")

    client = TequilaClient(
        api_key=args.api_key,
        currency=args.currency,
    )

    try:
        quote = client.find_cheapest(
            destination=args.destination,
            date_from=date_from,
            date_to=date_to,
            return_from=return_from,
            return_to=return_to,
            adults=args.adults,
            max_stopovers=args.max_stopovers,
        )
    except FlightSearchError as exc:
        parser.error(str(exc))
        return 1  # pragma: no cover - argparse.error 호출 시 종료되므로 실행되지 않음
    except ValueError as exc:
        parser.error(str(exc))
        return 1

    if not quote:
        print("조건에 맞는 항공권을 찾지 못했습니다.")
        return 0

    print("=== 최저가 항공권 ===")
    print(f"도착지: {args.destination.upper()}")
    print(f"총액: {quote.price:,.0f} {quote.currency}")
    print(f"예약 링크: {quote.deep_link}")
    print(f"탑승객: 성인 {args.adults}명")
    if args.max_stopovers is not None:
        print(f"최대 경유 수: {args.max_stopovers}")

    print("\n[여정]")
    for idx, seg in enumerate(quote.route, start=1):
        print(
            f"{idx}. {seg.origin} -> {seg.destination} / "
            f"{_format_datetime(seg.departure)} ~ {_format_datetime(seg.arrival)} / "
            f"{seg.flight_no}"
        )

    if return_from and return_to:
        print("\n(왕복 여정입니다)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
