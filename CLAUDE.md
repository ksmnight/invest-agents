# invest-agents

개인 주식 분석용 저장소. 종목 분석 요청은 `.claude/skills/stock-team` 절차로 처리한다.

## 세션 시작 시 준비
- `pip install requests matplotlib` (없을 때만)
- DART 키는 `.claude/skills/dart-analyst/.dart_env`에 들어 있고 dart.py가 자동으로 읽는다 (환경변수 `DART_API_KEY`가 있으면 그것이 우선). 리포트·로그에는 키를 출력하지 않는다
- 차트 한글 폰트가 없으면 `fonts-nanum` 설치를 시도하고, 실패하면 축·범례를 영문으로 표기한다

## 폴더
- `invest/reports/{코드}_{YYYYMMDD}/`: 에이전트 결과, report.md, 차트 PNG
- `invest/ir-calls/{종목명}.md`: 주담 통화 기록
- `invest/theses/{종목명}.md`: 이전 분석 요약 (다음 분석 때 달라진 점 비교)

## 규칙
- 한국어, 존댓말, 두괄식, 수치 중심. 수치마다 시점·출처
- 투자 판단은 사용자가 한다. 매매 실행·투자 권유 금지
- 분석이 끝나면 invest/ 변경분을 커밋·푸시한다
