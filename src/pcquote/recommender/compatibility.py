"""부품 간 호환성 규칙. 스펙 값이 없으면(파싱 실패) 막지 않고 통과시킨다."""

from collections.abc import Mapping

from pcquote.crawler.categories import Category as C
from pcquote.models import Part

PSU_HEADROOM = 1.3  # 예상 소비전력 대비 파워 여유율
BASE_SYSTEM_W = 100  # 메인보드·램·SSD·팬 등
DEFAULT_CPU_W = 125
DEFAULT_GPU_W = 220


def estimated_power_w(cpu: Part | None, gpu: Part | None) -> int:
    cpu_w = (cpu.specs.get("tdp") or DEFAULT_CPU_W) if cpu else 0
    gpu_w = (gpu.specs.get("power_w") or DEFAULT_GPU_W) if gpu else 0
    return BASE_SYSTEM_W + cpu_w + gpu_w


def required_psu_w(cpu: Part | None, gpu: Part | None) -> int:
    need = int(estimated_power_w(cpu, gpu) * PSU_HEADROOM)
    if gpu and gpu.specs.get("recommended_psu_w"):
        need = max(need, gpu.specs["recommended_psu_w"])
    return need


def _same(a: object, b: object) -> bool:
    return a is None or b is None or a == b


def is_compatible(category: C, part: Part, chosen: Mapping[C, Part]) -> bool:
    """이미 고른 부품들(chosen)과 part가 함께 쓰일 수 있는지."""
    s = part.specs
    cpu, board, gpu = chosen.get(C.CPU), chosen.get(C.MAINBOARD), chosen.get(C.GPU)

    match category:
        case C.CPU:
            if board and not _same(s.get("socket"), board.specs.get("socket")):
                return False
        case C.MAINBOARD:
            if cpu and not _same(s.get("socket"), cpu.specs.get("socket")):
                return False
            ram = chosen.get(C.RAM)
            if ram and not _same(s.get("ddr"), ram.specs.get("ddr")):
                return False
        case C.RAM:
            if board and not _same(s.get("ddr"), board.specs.get("ddr")):
                return False
        case C.PSU:
            wattage = s.get("wattage")
            if wattage is not None and wattage < required_psu_w(cpu, gpu):
                return False
        case C.CASE:
            factors = s.get("form_factors") or []
            board_ff = board.specs.get("form_factor") if board else None
            if factors and board_ff and board_ff not in factors:
                return False
    return True


def check_build(parts: Mapping[C, Part]) -> list[str]:
    """완성된 견적의 호환성 문제 목록 (비어 있으면 OK)."""
    problems: list[str] = []
    for category, part in parts.items():
        others = {c: p for c, p in parts.items() if c is not category}
        if not is_compatible(category, part, others):
            problems.append(f"{category.label} '{part.name}' 호환성 문제")
    if C.GPU not in parts:
        cpu = parts.get(C.CPU)
        if cpu and cpu.specs.get("has_igpu") is False:
            problems.append("그래픽카드가 없는데 CPU에 내장그래픽이 없습니다")
    return problems
