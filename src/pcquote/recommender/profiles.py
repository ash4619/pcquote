"""용도·게임 장르별 예산 배분 비율과 최소 사양."""

from dataclasses import dataclass, field
from enum import StrEnum

from pcquote.crawler.categories import Category as C


class Purpose(StrEnum):
    GAMING = "gaming"
    EDITING = "editing"
    DEV = "dev"
    OFFICE = "office"

    @property
    def label(self) -> str:
        return {
            Purpose.GAMING: "게임",
            Purpose.EDITING: "영상·사진 편집",
            Purpose.DEV: "개발",
            Purpose.OFFICE: "사무·인강",
        }[self]


class GameGenre(StrEnum):
    FPS = "fps"
    AAA_RPG = "aaa_rpg"
    MMORPG = "mmorpg"
    MOBA = "moba"
    STRATEGY_SIM = "strategy_sim"
    RACING_SIM = "racing_sim"

    @property
    def label(self) -> str:
        return GENRES[self].label

    @property
    def examples(self) -> str:
        return GENRES[self].examples


@dataclass(frozen=True)
class Requirements:
    min_ram_gb: int = 8
    min_vram_gb: int = 0
    min_ssd_gb: int = 500
    prefer_x3d: bool = False  # 캐시 큰 CPU 우선 (전략·시뮬)


@dataclass(frozen=True)
class Profile:
    ratios: dict[C, float]  # 합계 1.0, 0이면 해당 부품 생략
    requirements: Requirements = field(default_factory=Requirements)
    note: str = ""

    @property
    def core(self) -> C:
        """예산이 가장 많이 배정된 핵심 부품 (먼저 고르고, 남는 돈으로 업그레이드)."""
        return C.GPU if self.ratios.get(C.GPU, 0) >= self.ratios[C.CPU] else C.CPU


@dataclass(frozen=True)
class GenreAdjustment:
    label: str
    examples: str
    deltas: dict[C, float]
    requirements: Requirements
    note: str


BASE_PROFILES: dict[Purpose, Profile] = {
    Purpose.GAMING: Profile(
        ratios={
            C.GPU: 0.40,
            C.CPU: 0.20,
            C.MAINBOARD: 0.10,
            C.RAM: 0.08,
            C.SSD: 0.08,
            C.PSU: 0.06,
            C.CASE: 0.05,
            C.COOLER: 0.03,
        },
        requirements=Requirements(min_ram_gb=16, min_ssd_gb=1000),
    ),
    Purpose.EDITING: Profile(
        ratios={
            C.CPU: 0.30,
            C.GPU: 0.25,
            C.RAM: 0.15,
            C.SSD: 0.12,
            C.MAINBOARD: 0.09,
            C.PSU: 0.04,
            C.CASE: 0.03,
            C.COOLER: 0.02,
        },
        requirements=Requirements(min_ram_gb=32, min_vram_gb=8, min_ssd_gb=1000),
        note="렌더링·인코딩을 위해 CPU 코어와 램 용량을 우선했습니다.",
    ),
    Purpose.DEV: Profile(
        ratios={
            C.CPU: 0.32,
            C.MAINBOARD: 0.14,
            C.RAM: 0.20,
            C.SSD: 0.16,
            C.PSU: 0.07,
            C.CASE: 0.06,
            C.COOLER: 0.05,
            C.GPU: 0,
        },
        requirements=Requirements(min_ram_gb=32, min_ssd_gb=1000),
        note="별도 그래픽카드 없이 내장그래픽 CPU로 구성하고, 빌드·도커를 위해 램과 SSD를 넉넉히 잡았습니다.",
    ),
    Purpose.OFFICE: Profile(
        ratios={
            C.CPU: 0.28,
            C.MAINBOARD: 0.16,
            C.RAM: 0.14,
            C.SSD: 0.16,
            C.PSU: 0.10,
            C.CASE: 0.10,
            C.COOLER: 0.06,
            C.GPU: 0,
        },
        requirements=Requirements(min_ram_gb=16, min_ssd_gb=500),
        note="내장그래픽 CPU로 구성해 비용을 줄였습니다.",
    ),
}

GENRES: dict[GameGenre, GenreAdjustment] = {
    GameGenre.FPS: GenreAdjustment(
        label="FPS",
        examples="배틀그라운드, 발로란트, 오버워치",
        deltas={C.CPU: +0.05, C.GPU: -0.03},
        requirements=Requirements(min_ram_gb=16, min_ssd_gb=1000),
        note="높은 주사율을 위해 CPU 비중을 높였습니다.",
    ),
    GameGenre.AAA_RPG: GenreAdjustment(
        label="AAA·오픈월드 RPG",
        examples="사이버펑크 2077, 엘든 링",
        deltas={C.GPU: +0.08, C.CPU: -0.04},
        requirements=Requirements(min_ram_gb=32, min_vram_gb=8, min_ssd_gb=1000),
        note="고해상도 그래픽을 위해 그래픽카드를 최우선으로 하고 VRAM 8GB 이상, 램 32GB를 적용했습니다.",
    ),
    GameGenre.MMORPG: GenreAdjustment(
        label="MMORPG",
        examples="로스트아크, 월드 오브 워크래프트",
        deltas={C.CPU: +0.05},
        requirements=Requirements(min_ram_gb=32, min_ssd_gb=1000),
        note="대규모 전투의 CPU 부하를 고려해 CPU 비중을 높이고 램 32GB를 적용했습니다.",
    ),
    GameGenre.MOBA: GenreAdjustment(
        label="AOS·MOBA",
        examples="리그 오브 레전드",
        deltas={C.GPU: -0.10},
        requirements=Requirements(min_ram_gb=16, min_ssd_gb=500),
        note="요구 사양이 낮아 그래픽카드 비중을 줄이고 남는 예산을 다른 부품에 나눴습니다.",
    ),
    GameGenre.STRATEGY_SIM: GenreAdjustment(
        label="전략·시뮬레이션",
        examples="문명, 시티즈: 스카이라인, 팩토리오",
        deltas={C.CPU: +0.10, C.GPU: -0.10},
        requirements=Requirements(min_ram_gb=32, min_ssd_gb=1000, prefer_x3d=True),
        note="후반 연산이 무거워 CPU(캐시 큰 X3D 우선) 비중을 높이고 램 32GB를 적용했습니다.",
    ),
    GameGenre.RACING_SIM: GenreAdjustment(
        label="레이싱·비행 시뮬",
        examples="아세토 코르사, MS 플라이트 시뮬레이터",
        deltas={C.GPU: +0.03, C.CPU: +0.03},
        requirements=Requirements(min_ram_gb=32, min_vram_gb=8, min_ssd_gb=1000),
        note="그래픽과 물리 연산이 모두 무거워 CPU·GPU 비중을 함께 높였습니다.",
    ),
}


def _normalize(ratios: dict[C, float]) -> dict[C, float]:
    clamped = {c: max(0.0, r) for c, r in ratios.items()}
    total = sum(clamped.values())
    return {c: r / total for c, r in clamped.items()}


def get_profile(purpose: Purpose, genre: GameGenre | None = None) -> Profile:
    base = BASE_PROFILES[purpose]
    if purpose is not Purpose.GAMING or genre is None:
        return Profile(ratios=_normalize(base.ratios), requirements=base.requirements, note=base.note)

    adj = GENRES[genre]
    ratios = {c: base.ratios.get(c, 0) + adj.deltas.get(c, 0) for c in base.ratios}
    return Profile(ratios=_normalize(ratios), requirements=adj.requirements, note=adj.note)
