---
name: stock-team
description: "종목 분석해줘", "{종목} thesis 검증", "/stock-team {종목}" 요청 시 사용. 서브에이전트 4개를 병렬로 돌려 stock-thesis-analysis 형식의 종합 리포트를 만든다.
---

# 종목 분석 팀 실행 절차

## 1. 준비 (메인)
- 종목명·코드·시장(KR/US) 확정. 애매하면 사용자에게 1회 질문
- 작업폴더 생성: invest/reports/{코드}_{YYYYMMDD}/ (저장소 루트 기준)
- 사용자 thesis 한 줄 확인. 없으면 "thesis 없음, 중립 분석"으로 진행
- invest/ir-calls/{종목명}.md, invest/theses/{종목명}.md 가 있으면 읽고 요점만 메모

## 2. 병렬 실행 (한 메시지에서 4개 동시 호출)
각 에이전트에 전달: 종목명, 코드, 시장, 작업폴더 경로, 오늘 날짜
- fundamentals-analyst
- valuation-analyst
- industry-analyst
- bear-case-reviewer (thesis 한 줄만 추가 전달. 주담 기록·다른 결과는 전달하지 않음)

## 3. 통합 (메인)
- 4개 결과 파일을 읽고 수치 대조. 충돌 시 출처 신뢰도 순서로 채택하고 차이 표시
- 주담 통화 내용과 공시·데이터가 어긋나는 부분 별도 표시
- 이전 thesis 파일이 있으면 "그때 대비 달라진 점" 표 추가
- matplotlib으로 선 그래프 PNG 생성 (quarterly.csv, consensus.csv, industry.csv) → 작업폴더 저장

## 4. 최종 리포트: {작업폴더}/report.md
stock-thesis-analysis 8장 순서:
1. 결론 (thesis 한 줄)
2. 실적·밸류에이션 (12분기 차트, Forward PER 3개년, FCF, 경쟁사, 가속 판정표)
3. 산업 큰 흐름 (차트 + 컨센서스 대비 전망, 공급 측)
4. 리스크 (bear-case-reviewer 결과 반영)
5. 매도 조건 표
6. 확신 점검: AskUserQuestion 4문항 (stock-thesis-analysis 7장)
7. 마지막 텍스트 한 줄: "대시보드 형태로 정리할까요?"

## 5. 마무리
- invest/theses/{종목명}.md 를 20줄 이내로 갱신 (이전 버전은 invest/theses/_archive/ 로 이동)
- 작업폴더와 theses 변경분을 커밋·푸시 (클라우드 세션은 끝나면 파일이 사라지므로 필수)
- 화면에는 결론 + 가속 판정 + 매도 조건 표 + report.md 경로만 출력
