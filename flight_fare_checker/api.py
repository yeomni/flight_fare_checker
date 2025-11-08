from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests


class FlightSearchError(RuntimeError):
    """항공권 검색 과정에서 발생한 예외."""


@dataclass
class FlightSegment:
    departure: datetime
    arrival: datetime
    origin: str
    destination: str
    airline: str
    flight_no: str


@dataclass
class FlightQuote:
    price: int
    currency: str
    deep_link: str
    route: List[FlightSegment]
    booking_token: str


class TequilaClient:
    """Kiwi.com Tequila API를 사용해 항공권을 조회합니다."""

    BASE_URL = "https://api.tequila.kiwi.com/v2/search"

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_airport: str = "ICN",
        currency: str = "KRW",
        timeout: float = 15.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("TEQUILA_API_KEY")
        if not self.api_key:
            raise FlightSearchError(
                "TEQUILA_API_KEY 환경 변수가 설정되지 않았습니다. Kiwi.com Tequila API 키를 등록해주세요."
            )
        self.base_airport = base_airport
        self.currency = currency
        self.timeout = timeout

    def find_cheapest(
        self,
        destination: str,
        date_from: datetime,
        date_to: datetime,
        return_from: Optional[datetime] = None,
        return_to: Optional[datetime] = None,
        adults: int = 1,
        max_stopovers: Optional[int] = None,
    ) -> Optional[FlightQuote]:
        """주어진 조건에서 최저가 항공권을 1건 조회합니다."""
        params: Dict[str, Any] = {
            "fly_from": self.base_airport,
            "fly_to": destination.upper(),
            "date_from": date_from.strftime("%d/%m/%Y"),
            "date_to": date_to.strftime("%d/%m/%Y"),
            "curr": self.currency,
            "limit": 1,
            "sort": "price",
            "adults": adults,
            "one_for_city": 1,
        }

        if return_from and return_to:
            params["return_from"] = return_from.strftime("%d/%m/%Y")
            params["return_to"] = return_to.strftime("%d/%m/%Y")
        elif return_from or return_to:
            raise ValueError("왕복 여행의 경우 --return-from과 --return-to를 모두 지정해야 합니다.")

        if max_stopovers is not None:
            params["max_stopovers"] = max(0, max_stopovers)

        response = requests.get(
            self.BASE_URL,
            headers={"apikey": self.api_key},
            params=params,
            timeout=self.timeout,
        )

        if response.status_code != 200:
            raise FlightSearchError(
                f"Tequila API 호출 실패 (HTTP {response.status_code}): {response.text}"
            )

        payload = response.json()
        data = payload.get("data", [])
        if not data:
            return None

        quote = data[0]
        segments = [
            FlightSegment(
                departure=datetime.fromisoformat(seg["local_departure"].replace("Z", "+00:00")),
                arrival=datetime.fromisoformat(seg["local_arrival"].replace("Z", "+00:00")),
                origin=seg["flyFrom"],
                destination=seg["flyTo"],
                airline=seg["airline"],
                flight_no=f'{seg["airline"]}{seg["flight_no"]}',
            )
            for seg in quote.get("route", [])
        ]

        return FlightQuote(
            price=int(round(quote["price"])),
            currency=self.currency,
            deep_link=quote.get("deep_link", ""),
            route=segments,
            booking_token=quote.get("booking_token", ""),
        )
