from pcquote.crawler.categories import Category as C
from pcquote.models import Part
from pcquote.recommender.compatibility import check_build, is_compatible, required_psu_w


def part(category: C, **specs) -> Part:
    return Part(danawa_code=str(id(specs)), category=category, name=f"{category}", price=1, specs=specs)


CPU_AM5 = part(C.CPU, socket="AM5", tdp=65, has_igpu=False)
BOARD_AM5 = part(C.MAINBOARD, socket="AM5", ddr="DDR5", form_factor="ATX")
BOARD_1700 = part(C.MAINBOARD, socket="1700", ddr="DDR4", form_factor="M-ATX")
GPU = part(C.GPU, power_w=250, recommended_psu_w=650)


def test_socket_must_match():
    assert is_compatible(C.MAINBOARD, BOARD_AM5, {C.CPU: CPU_AM5})
    assert not is_compatible(C.MAINBOARD, BOARD_1700, {C.CPU: CPU_AM5})


def test_ddr_must_match():
    assert is_compatible(C.RAM, part(C.RAM, ddr="DDR5"), {C.MAINBOARD: BOARD_AM5})
    assert not is_compatible(C.RAM, part(C.RAM, ddr="DDR4"), {C.MAINBOARD: BOARD_AM5})


def test_case_form_factor():
    mitx_case = part(C.CASE, form_factors=["M-ATX", "M-ITX"])
    assert not is_compatible(C.CASE, mitx_case, {C.MAINBOARD: BOARD_AM5})
    assert is_compatible(C.CASE, mitx_case, {C.MAINBOARD: BOARD_1700})


def test_psu_wattage():
    # (100 + 65 + 250) * 1.3 = 539 이지만 그래픽카드 권장 650W가 더 크다
    assert required_psu_w(CPU_AM5, GPU) == 650
    chosen = {C.CPU: CPU_AM5, C.GPU: GPU}
    assert not is_compatible(C.PSU, part(C.PSU, wattage=600), chosen)
    assert is_compatible(C.PSU, part(C.PSU, wattage=700), chosen)


def test_unknown_specs_do_not_block():
    assert is_compatible(C.MAINBOARD, part(C.MAINBOARD), {C.CPU: CPU_AM5})


def test_check_build_flags_missing_igpu():
    problems = check_build({C.CPU: CPU_AM5, C.MAINBOARD: BOARD_AM5})
    assert any("내장그래픽" in p for p in problems)
