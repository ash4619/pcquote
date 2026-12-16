from pcquote.crawler.categories import Category as C
from pcquote.crawler.specs import normalize


def test_cpu():
    s = normalize(
        C.CPU,
        "AMD 라이젠7-6세대 9800X3D (그래니트 릿지)",
        "AMD(소켓AM5) / 4nm / 8코어 / 16스레드 / TDP: 120W / DDR5 / 내장그래픽: 탑재",
    )
    assert s == {"socket": "AM5", "tdp": 120, "cores": 8, "has_igpu": True, "x3d": True}


def test_intel_f_model_has_no_igpu():
    s = normalize(C.CPU, "인텔 코어 울트라5 시리즈2 225F", "인텔(소켓1851) / 10코어 / PBP: 65W")
    assert s["socket"] == "1851"
    assert s["tdp"] == 65
    assert s["has_igpu"] is False


def test_mainboard():
    s = normalize(C.MAINBOARD, "ASRock B650M PRO RS", "AMD(소켓AM5) / AMD B650 / M-ATX (24.4x24.4cm) / DDR5")
    assert s == {"socket": "AM5", "ddr": "DDR5", "form_factor": "M-ATX"}


def test_ram_kit_capacity():
    s = normalize(C.RAM, "TeamGroup DDR5-6000 CL30 패키지 (32GB(16Gx2))", "DDR5 / PC5-48000 / 32GB(16Gx2)")
    assert s == {"ddr": "DDR5", "capacity_gb": 32}


def test_gpu():
    s = normalize(
        C.GPU,
        "RTX 5070 12GB",
        "RTX 5070 / GDDR7(DDR7) / 메모리 용량: 12GB / 사용전력: 최대 250W / 정격파워 650W 이상",
    )
    assert s == {"vram_gb": 12, "power_w": 250, "recommended_psu_w": 650}


def test_ssd_tb():
    s = normalize(C.SSD, "삼성전자 990 PRO (2TB)", "M.2 (2280) / NVMe / 용량: 2TB")
    assert s == {"capacity_gb": 2000, "nvme": True}


def test_psu():
    assert normalize(C.PSU, "파워 750W", "ATX 파워 / 정격출력: 750W")["wattage"] == 750
    assert normalize(C.PSU, "마이크로닉스 600W", "ATX 파워")["wattage"] == 600


def test_case_form_factors():
    s = normalize(C.CASE, "케이스", "PC케이스(ATX) / 미들타워 / 장착보드: 표준-ATX, Micro-ATX, Mini-ITX")
    assert set(s["form_factors"]) == {"ATX", "M-ATX", "M-ITX"}

    itx = normalize(C.CASE, "케이스", "PC케이스(M-ITX) / 장착보드: Mini-ITX")
    assert itx["form_factors"] == ["M-ITX"]

    bare = normalize(C.CASE, "케이스", "PC케이스(ATX) / 미들타워")
    assert "ATX" in bare["form_factors"] and "M-ATX" in bare["form_factors"]
