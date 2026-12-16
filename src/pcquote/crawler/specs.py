"""다나와 스펙 문자열(" / "로 구분)을 추천 엔진이 쓰는 정규화 값으로 바꾼다."""

import re
from typing import Any

from pcquote.crawler.categories import Category

FORM_FACTORS = ("E-ATX", "ATX", "M-ATX", "M-ITX")

_SOCKET = re.compile(r"소켓\s*(AM4|AM5|\d{4})", re.IGNORECASE)
_DDR = re.compile(r"\bDDR([45])\b", re.IGNORECASE)
_WATT = re.compile(r"(\d{2,4})\s*W\b", re.IGNORECASE)
_GB = re.compile(r"(\d+)\s*GB", re.IGNORECASE)
_TB = re.compile(r"(\d+(?:\.\d+)?)\s*TB", re.IGNORECASE)
_BARE_FORM_FACTOR = re.compile(r"(?<![\w-])(E-ATX|M-ATX|M-ITX|ATX)(?![\w-])", re.IGNORECASE)

# 케이스 '장착보드' 표기 → 정규화된 폼팩터
_CASE_BOARD_ALIASES = {
    "E-ATX": ("Extended-ATX", "E-ATX", "EATX"),
    "ATX": ("표준-ATX", "Standard-ATX"),
    "M-ATX": ("Micro-ATX", "M-ATX", "mATX"),
    "M-ITX": ("Mini-ITX", "M-ITX", "mITX"),
}


def _tokens(spec_text: str) -> list[str]:
    return [t.strip() for t in spec_text.split("/") if t.strip()]


def _labeled_int(tokens: list[str], label: str, pattern: re.Pattern[str]) -> int | None:
    for token in tokens:
        if token.replace(" ", "").startswith(label.replace(" ", "")):
            m = pattern.search(token)
            if m:
                return int(m.group(1))
    return None


def _socket(text: str) -> str | None:
    m = _SOCKET.search(text)
    return m.group(1).upper() if m else None


def _ddr(text: str) -> str | None:
    m = _DDR.search(text)
    return f"DDR{m.group(1)}" if m else None


def _board_form_factor(tokens: list[str]) -> str | None:
    for token in tokens:
        head = token.split("(")[0].strip().upper()
        if head in FORM_FACTORS:
            return head
    return None


def _case_form_factors(text: str) -> list[str]:
    found: list[str] = []
    for factor, aliases in _CASE_BOARD_ALIASES.items():
        if any(alias.lower() in text.lower() for alias in aliases):
            found.append(factor)
    # 장착보드 표기 없이 "PC케이스(ATX)" 처럼 폼팩터만 있는 경우
    if not found:
        found = list(dict.fromkeys(m.upper() for m in _BARE_FORM_FACTOR.findall(text)))
    # 큰 보드를 지원하면 작은 보드도 장착 가능
    if "ATX" in found or "E-ATX" in found:
        found = list(dict.fromkeys([*found, "M-ATX", "M-ITX"]))
    return found


def _capacity_gb(text: str) -> int | None:
    m = _TB.search(text)
    if m:
        return int(float(m.group(1)) * 1000)
    m = _GB.search(text)
    return int(m.group(1)) if m else None


def _ram_capacity_gb(name: str, spec_text: str) -> int | None:
    # "32GB(16Gx2)" 처럼 키트 총용량이 먼저 나온다.
    for text in (name, spec_text):
        m = _GB.search(text)
        if m:
            return int(m.group(1))
    return None


def normalize(category: Category, name: str, spec_text: str) -> dict[str, Any]:
    tokens = _tokens(spec_text)
    full = f"{name} / {spec_text}"
    specs: dict[str, Any] = {}

    match category:
        case Category.CPU:
            specs["socket"] = _socket(full)
            specs["tdp"] = _labeled_int(tokens, "TDP", _WATT) or _labeled_int(tokens, "PBP", _WATT)
            cores = re.search(r"(\d+)\s*코어", spec_text)
            specs["cores"] = int(cores.group(1)) if cores else None
            if "내장그래픽: 미탑재" in spec_text.replace(" :", ":"):
                specs["has_igpu"] = False
            elif "내장그래픽: 탑재" in spec_text.replace(" :", ":"):
                specs["has_igpu"] = True
            else:
                specs["has_igpu"] = not re.search(r"\d{3,5}F\b", name)  # 인텔 F 모델은 내장그래픽 없음
            specs["x3d"] = "X3D" in name.upper()
        case Category.MAINBOARD:
            specs["socket"] = _socket(full)
            specs["ddr"] = _ddr(spec_text)
            specs["form_factor"] = _board_form_factor(tokens)
        case Category.RAM:
            specs["ddr"] = _ddr(full)
            specs["capacity_gb"] = _ram_capacity_gb(name, spec_text)
        case Category.GPU:
            specs["vram_gb"] = _labeled_int(tokens, "메모리 용량", _GB)
            specs["power_w"] = _labeled_int(tokens, "사용전력", _WATT)
            specs["recommended_psu_w"] = _labeled_int(tokens, "정격파워", _WATT)
        case Category.SSD:
            specs["capacity_gb"] = _capacity_gb(next((t for t in tokens if t.startswith("용량")), "") or name)
            specs["nvme"] = "NVMe" in spec_text
        case Category.PSU:
            specs["wattage"] = _labeled_int(tokens, "정격출력", _WATT) or (
                int(m.group(1)) if (m := _WATT.search(name)) else None
            )
        case Category.CASE:
            board_text = next((t for t in tokens if t.startswith("장착보드")), spec_text)
            specs["form_factors"] = _case_form_factors(board_text)
        case Category.COOLER:
            specs["type"] = "수랭" if "수랭" in full else "공랭"

    return specs
