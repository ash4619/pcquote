from enum import StrEnum


class Category(StrEnum):
    CPU = "cpu"
    MAINBOARD = "mainboard"
    RAM = "ram"
    GPU = "gpu"
    SSD = "ssd"
    PSU = "psu"
    CASE = "case"
    COOLER = "cooler"

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def danawa_code(self) -> str:
        """다나와 목록 페이지의 cate 값. (실제 사이트에서 재확인 필요)"""
        return _DANAWA_CODES[self]


_LABELS = {
    Category.CPU: "CPU",
    Category.MAINBOARD: "메인보드",
    Category.RAM: "메모리",
    Category.GPU: "그래픽카드",
    Category.SSD: "SSD",
    Category.PSU: "파워",
    Category.CASE: "케이스",
    Category.COOLER: "CPU 쿨러",
}

_DANAWA_CODES = {
    Category.CPU: "112747",
    Category.MAINBOARD: "112751",
    Category.RAM: "112752",
    Category.GPU: "112753",
    Category.SSD: "112760",
    Category.PSU: "112777",
    Category.CASE: "112775",
    Category.COOLER: "11236920",
}
