# flight_fare_checker

ICN(인천국제공항)을 출발지로 하는 최저가 항공권을 조회하는 macOS용 GUI 애플리케이션입니다. Kiwi.com의 Tequila API를 활용하며 기본 통화는 KRW입니다. (CLI 버전도 함께 제공됩니다.)

## 준비 사항

- Python 3.10 이상
- Kiwi.com Tequila API 키 (무료 요금제 가능)  
  [https://tequila.kiwi.com/portal/login](https://tequila.kiwi.com/portal/login) 에서 발급 후 환경 변수 `TEQUILA_API_KEY` 로 등록하세요.

```bash
export TEQUILA_API_KEY="발급받은_API_키"
```

## 설치

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## GUI 실행 (macOS)

```bash
python3 -m flight_fare_checker
```

- 실행 후 나타나는 창에서 도착지 공항 코드, 날짜, 옵션 등을 입력하고 `최저가 검색` 버튼을 클릭하세요.
- `Tequila API 키` 입력란을 비워두면 환경 변수 `TEQUILA_API_KEY` 값을 사용합니다.

### 독립 실행형 앱 번들 만들기 (선택 사항)

pyinstaller를 사용하면 `.app` 번들을 생성해 더블클릭으로 실행할 수 있습니다.

```bash
pip install pyinstaller
pyinstaller --name "FlightFareChecker" --windowed -m flight_fare_checker.gui
```

빌드가 완료되면 `dist/FlightFareChecker.app` 이 생성됩니다.

## CLI 사용법

```bash
python3 -m flight_fare_checker.cli <도착지_공항코드> [옵션]
```

예시:

```bash
python3 -m flight_fare_checker.cli NRT --date-from 2025-12-01 --date-to 2025-12-10 --max-stopovers 0
```

주요 옵션:

- `--date-from`, `--date-to`: 출발 가능 기간(기본값: 오늘 ~ 오늘+30일)
- `--return-from`, `--return-to`: 왕복 조회 시 귀국 기간
- `--adults`: 성인 탑승객 수 (기본값: 1)
- `--max-stopovers`: 허용 경유 수 (0이면 직항만 검색)
- `--currency`: 표시 통화 (기본값: KRW)
- `--api-key`: 환경 변수 대신 직접 API 키를 넘길 때 사용

## 참고 사항

- 조건에 맞는 여정 중 최저가 1건만 반환합니다.
- Kiwi.com API 정책에 따라 요청 제한이 있으니, 과도한 호출은 피하세요.