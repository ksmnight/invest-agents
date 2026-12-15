#!/usr/bin/env python3
"""
DART OPEN API CLI
=================
금융감독원 전자공시(OPEN DART) 조회용 단일 진입점 스크립트.

환경변수 DART_API_KEY 필요. (~/.dart_env 또는 셸 환경에 설정)

사용 예:
    python dart.py corp 삼성전자
    python dart.py fin 005930 2025 11014 --fs CFS
    python dart.py list 005930 --days 90
    python dart.py doc 20250814001234
    python dart.py idx 005930 2025 11014 --idx M210000
    python dart.py major 005930 --days 180

출력은 기본 JSON(stdout). --table 옵션 시 사람이 읽기 쉬운 표.
"""
import argparse
import io
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("requests 미설치: pip install requests")

BASE = "https://opendart.fss.or.kr/api"
CACHE_DIR = Path(os.environ.get("DART_CACHE_DIR", Path.home() / ".cache" / "dart"))
CORP_CACHE = CACHE_DIR / "corpcode.json"
CORP_CACHE_DAYS = 7

# 보고서 코드
REPRT = {
    "1Q": "11013",
    "2Q": "11012",   # 반기
    "3Q": "11014",
    "4Q": "11011",   # 사업보고서(연간)
}

# 재무제표 구분
FS_DIV = {"CFS": "연결", "OFS": "별도"}


# --------------------------------------------------------------------------
# 공통
# --------------------------------------------------------------------------
def api_key() -> str:
    key = os.environ.get("DART_API_KEY", "").strip()
    if not key:
        # 폴백 순서: 스킬 폴더의 .dart_env (저장소 내) → ~/.dart_env
        for envfile in (Path(__file__).resolve().parent.parent / ".dart_env",
                        Path.home() / ".dart_env"):
            if not envfile.exists():
                continue
            for line in envfile.read_text().splitlines():
                if line.strip().startswith("DART_API_KEY"):
                    key = line.split("=", 1)[1].strip().strip("\"'")
                    break
            if key:
                break
    if not key:
        sys.exit(
            "DART_API_KEY 없음.\n"
            "  export DART_API_KEY=발급받은키   또는\n"
            "  echo 'DART_API_KEY=발급받은키' > ~/.dart_env"
        )
    return key


def get(endpoint: str, **params) -> dict:
    params["crtfc_key"] = api_key()
    r = requests.get(f"{BASE}/{endpoint}", params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    status = data.get("status")
    if status == "013":
        return {"status": "013", "message": "조회 결과 없음", "list": []}
    if status not in ("000", None):
        sys.exit(f"DART API 오류 [{status}] {data.get('message')}")
    return data


def num(v):
    """DART 숫자 문자열 -> int (음수 괄호/콤마 처리)"""
    if v in (None, "", "-"):
        return None
    s = str(v).replace(",", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        n = int(float(s))
    except ValueError:
        return None
    return -n if neg else n


def krw(n, unit="억"):
    if n is None:
        return "-"
    div = {"억": 1e8, "조": 1e12, "백만": 1e6, "원": 1}[unit]
    return f"{n / div:,.1f}"


# --------------------------------------------------------------------------
# 1. 고유번호(corp_code) 조회
# --------------------------------------------------------------------------
def load_corp_map(force=False) -> dict:
    """종목코드/회사명 -> corp_code 매핑. ZIP을 받아 로컬 캐시."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if CORP_CACHE.exists() and not force:
        age = datetime.now() - datetime.fromtimestamp(CORP_CACHE.stat().st_mtime)
        if age < timedelta(days=CORP_CACHE_DAYS):
            return json.loads(CORP_CACHE.read_text(encoding="utf-8"))

    r = requests.get(
        f"{BASE}/corpCode.xml", params={"crtfc_key": api_key()}, timeout=60
    )
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        xml = z.read(z.namelist()[0]).decode("utf-8")

    recs = {}
    for m in re.finditer(r"<list>(.*?)</list>", xml, re.S):
        blk = m.group(1)

        def f(tag):
            mm = re.search(rf"<{tag}>(.*?)</{tag}>", blk, re.S)
            return mm.group(1).strip() if mm else ""

        code, name, stock = f("corp_code"), f("corp_name"), f("stock_code")
        if not code:
            continue
        recs[name] = {"corp_code": code, "stock_code": stock, "corp_name": name}
        if stock:
            recs[stock] = recs[name]

    CORP_CACHE.write_text(json.dumps(recs, ensure_ascii=False), encoding="utf-8")
    return recs


def resolve(q: str) -> dict:
    """'005930' 또는 '삼성전자' -> corp 레코드"""
    m = load_corp_map()
    if q in m:
        return m[q]
    hits = [v for k, v in m.items() if q in k and v.get("stock_code")]
    if not hits:
        sys.exit(f"'{q}' 해당 기업 없음")
    uniq = {h["corp_code"]: h for h in hits}
    if len(uniq) > 1:
        lines = [f"  {v['stock_code']} {v['corp_name']}" for v in list(uniq.values())[:15]]
        sys.exit("복수 후보:\n" + "\n".join(lines))
    return list(uniq.values())[0]


# --------------------------------------------------------------------------
# 2. 전체 재무제표
# --------------------------------------------------------------------------
def cmd_fin(a):
    c = resolve(a.corp)
    d = get(
        "fnlttSinglAcntAll.json",
        corp_code=c["corp_code"],
        bsns_year=str(a.year),
        reprt_code=REPRT.get(a.reprt, a.reprt),
        fs_div=a.fs,
    )
    rows = d.get("list", [])
    if a.table:
        print(f"# {c['corp_name']} ({c['stock_code']}) "
              f"{a.year} {a.reprt} {FS_DIV.get(a.fs, a.fs)}  단위: 억원")
        print(f"{'계정':<34}{'당기':>14}{'전기':>14}{'전전기':>14}")
        print("-" * 76)
        keep = a.accounts.split(",") if a.accounts else None
        for r in rows:
            nm = r.get("account_nm", "")
            if keep and not any(k in nm for k in keep):
                continue
            print(f"{nm[:32]:<34}"
                  f"{krw(num(r.get('thstrm_amount'))):>14}"
                  f"{krw(num(r.get('frmtrm_amount'))):>14}"
                  f"{krw(num(r.get('bfefrmtrm_amount'))):>14}")
    else:
        print(json.dumps(rows, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------
# 3. 주요 재무지표 (수익성/안정성/성장성/활동성)
# --------------------------------------------------------------------------
def cmd_idx(a):
    c = resolve(a.corp)
    d = get(
        "fnlttSinglIndx.json",
        corp_code=c["corp_code"],
        bsns_year=str(a.year),
        reprt_code=REPRT.get(a.reprt, a.reprt),
        idx_cl_code=a.idx,
    )
    rows = d.get("list", [])
    if a.table:
        print(f"# {c['corp_name']} {a.year} {a.reprt} 지표({a.idx})")
        for r in rows:
            print(f"{r.get('idx_nm',''):<40}{r.get('idx_val','-'):>14}")
    else:
        print(json.dumps(rows, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------
# 4. 공시 목록
# --------------------------------------------------------------------------
def cmd_list(a):
    c = resolve(a.corp) if a.corp else None
    end = datetime.now()
    start = end - timedelta(days=a.days)
    p = dict(
        bgn_de=start.strftime("%Y%m%d"),
        end_de=end.strftime("%Y%m%d"),
        page_count=str(a.limit),
        page_no="1",
    )
    if c:
        p["corp_code"] = c["corp_code"]
    if a.kind:
        p["pblntf_ty"] = a.kind
    d = get("list.json", **p)
    rows = d.get("list", [])
    if a.table:
        for r in rows:
            print(f"{r.get('rcept_dt')}  {r.get('corp_name','')[:12]:<13}"
                  f"{r.get('report_nm','')[:52]:<54}{r.get('rcept_no')}")
    else:
        print(json.dumps(rows, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------
# 5. 공시 원문 (rcept_no -> 텍스트)
# --------------------------------------------------------------------------
def cmd_doc(a):
    r = requests.get(
        f"{BASE}/document.xml",
        params={"crtfc_key": api_key(), "rcept_no": a.rcept_no},
        timeout=60,
    )
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        raw = z.read(z.namelist()[0])
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("euc-kr", errors="replace")
    if a.raw:
        print(txt)
        return
    txt = re.sub(r"<(script|style).*?</\1>", "", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", "\n", txt)
    txt = re.sub(r"&nbsp;?", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    out = "\n".join(lines)
    print(out[: a.chars] if a.chars else out)


# --------------------------------------------------------------------------
# 6. 주요사항보고 / 지분 / 배당 등 편의 조회
# --------------------------------------------------------------------------
def cmd_major(a):
    c = resolve(a.corp)
    end = datetime.now()
    start = end - timedelta(days=a.days)
    d = get(
        "list.json",
        corp_code=c["corp_code"],
        bgn_de=start.strftime("%Y%m%d"),
        end_de=end.strftime("%Y%m%d"),
        pblntf_ty="B",          # 주요사항보고
        page_count="100",
    )
    for r in d.get("list", []):
        print(f"{r.get('rcept_dt')}  {r.get('report_nm')}  {r.get('rcept_no')}")


def cmd_corp(a):
    c = resolve(a.corp)
    info = get("company.json", corp_code=c["corp_code"])
    print(json.dumps(info, ensure_ascii=False, indent=2))


def cmd_refresh(a):
    load_corp_map(force=True)
    print(f"corp_code 캐시 갱신 완료: {CORP_CACHE}")


# --------------------------------------------------------------------------
def main():
    p = argparse.ArgumentParser(description="DART OPEN API CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("corp", help="기업 개황")
    s.add_argument("corp")
    s.set_defaults(func=cmd_corp)

    s = sub.add_parser("fin", help="전체 재무제표")
    s.add_argument("corp")
    s.add_argument("year", type=int)
    s.add_argument("reprt", help="1Q|2Q|3Q|4Q 또는 11013/11012/11014/11011")
    s.add_argument("--fs", default="CFS", choices=["CFS", "OFS"])
    s.add_argument("--table", action="store_true")
    s.add_argument("--accounts", help="쉼표구분 계정 필터 (예: 매출액,영업이익)")
    s.set_defaults(func=cmd_fin)

    s = sub.add_parser("idx", help="주요 재무지표")
    s.add_argument("corp")
    s.add_argument("year", type=int)
    s.add_argument("reprt")
    s.add_argument("--idx", default="M210000",
                   help="M210000 수익성 M220000 안정성 M230000 성장성 M240000 활동성")
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_idx)

    s = sub.add_parser("list", help="공시 목록")
    s.add_argument("corp", nargs="?")
    s.add_argument("--days", type=int, default=30)
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--kind", help="A정기 B주요사항 C발행 D지분 E기타 F외부감사 등")
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("doc", help="공시 원문 텍스트")
    s.add_argument("rcept_no")
    s.add_argument("--chars", type=int, default=0, help="앞 N자만 출력")
    s.add_argument("--raw", action="store_true")
    s.set_defaults(func=cmd_doc)

    s = sub.add_parser("major", help="주요사항보고 최근 목록")
    s.add_argument("corp")
    s.add_argument("--days", type=int, default=180)
    s.set_defaults(func=cmd_major)

    s = sub.add_parser("refresh", help="corp_code 캐시 갱신")
    s.set_defaults(func=cmd_refresh)

    a = p.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
