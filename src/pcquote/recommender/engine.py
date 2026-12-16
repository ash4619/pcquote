"""규칙 기반 견적 추천.

1. 용도(+장르) 프로필의 비율대로 부품별 예산을 나눈다.
2. 핵심 부품 → 나머지 CPU/GPU → 메인보드 → 램 → SSD → 파워 → 케이스 → 쿨러 순으로,
   배정 예산 안에서 앞서 고른 부품과 호환되는 가장 좋은(비싼·인기 있는) 부품을 고른다.
   쓰고 남은/초과한 금액은 다음 부품으로 이월한다.
3. 남은 예산으로 핵심 부품 업그레이드를 시도한다.

네트워크·DB·웹을 모르는 순수 로직이다. 성능 점수가 없어 v1은 가격·인기순위를 성능 대용으로 쓴다.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from pcquote.crawler.categories import Category as C
from pcquote.models import Part
from pcquote.recommender.compatibility import check_build, is_compatible
from pcquote.recommender.profiles import GameGenre, Profile, Purpose, Requirements, get_profile

OPTIONAL = {C.COOLER}  # 못 고르면 CPU 기본 쿨러 사용
# 가격이 성능으로 이어지지 않는 부품: 예산 안에서 인기순으로 고르고 남는 돈은 CPU/GPU로 돌린다
SUPPORT = {C.MAINBOARD, C.PSU, C.CASE, C.COOLER}
SUPPORT_TIER_FLOOR = 0.5


class RecommendationError(ValueError):
    pass


@dataclass
class QuoteItem:
    category: C
    part: Part
    allocated: int  # 프로필 비율로 배정된 예산


@dataclass
class Quote:
    purpose: Purpose
    genre: GameGenre | None
    budget: int
    profile: Profile
    items: list[QuoteItem] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(i.part.price for i in self.items)

    @property
    def remaining(self) -> int:
        return self.budget - self.total

    def parts(self) -> dict[C, Part]:
        return {i.category: i.part for i in self.items}


def _meets(category: C, part: Part, req: Requirements) -> bool:
    s = part.specs
    match category:
        case C.RAM:
            return (s.get("capacity_gb") or req.min_ram_gb) >= req.min_ram_gb
        case C.GPU:
            return (s.get("vram_gb") or req.min_vram_gb) >= req.min_vram_gb
        case C.SSD:
            return (s.get("capacity_gb") or req.min_ssd_gb) >= req.min_ssd_gb
    return True


def _requirement_warning(category: C, req: Requirements) -> str:
    target = {
        C.RAM: f"램 {req.min_ram_gb}GB",
        C.GPU: f"VRAM {req.min_vram_gb}GB",
        C.SSD: f"SSD {req.min_ssd_gb:,}GB",
    }.get(category, category.label)
    return f"예산이 부족해 권장 사양({target} 이상)을 맞추지 못했습니다."


class _Builder:
    def __init__(
        self,
        profile: Profile,
        budget: int,
        candidates: Mapping[C, Sequence[Part]],
        core_scale: float = 1.0,
    ) -> None:
        self.profile = profile
        self.req = profile.requirements
        self.budget = budget
        self.candidates = candidates
        self.core_scale = core_scale  # CPU/GPU에 쓸 수 있는 몫을 줄여 최소 사양 부품 몫을 확보
        self.chosen: dict[C, Part] = {}
        self.warnings: list[str] = []
        self.relaxed = False  # 최소 사양을 못 맞춘 부품이 있는지
        self.needs_gpu = profile.ratios.get(C.GPU, 0) > 0
        self.order = self._order()

    def _order(self) -> list[C]:
        core = self.profile.core
        other = C.CPU if core is C.GPU else C.GPU
        order = [core, other, C.MAINBOARD, C.RAM, C.SSD, C.PSU, C.CASE, C.COOLER]
        return [c for c in order if self.profile.ratios.get(c, 0) > 0]

    # --- 후보 필터 -------------------------------------------------------
    def _viable(self, category: C, part: Part, chosen: Mapping[C, Part]) -> bool:
        if not is_compatible(category, part, chosen):
            return False
        if category is C.CPU:
            if not self.needs_gpu and part.specs.get("has_igpu") is False:
                return False
            # 소켓이 맞는 메인보드가 하나도 없으면 고를 수 없다
            return any(
                is_compatible(C.MAINBOARD, b, {C.CPU: part}) for b in self.candidates.get(C.MAINBOARD, [])
            )
        if category is C.MAINBOARD:
            # DDR 규격이 맞는 램이 있어야 한다
            return any(is_compatible(C.RAM, r, {C.MAINBOARD: part}) for r in self.candidates.get(C.RAM, []))
        return True

    def _cheapest(self, category: C, strict: bool = True) -> int:
        all_prices = [p.price for p in self.candidates.get(category, [])]
        if strict:
            prices = [p.price for p in self.candidates.get(category, []) if _meets(category, p, self.req)]
            all_prices = prices or all_prices
        return min(all_prices, default=0)

    def _reserve(self, categories: Sequence[C], strict: bool = True) -> int:
        return sum(self._cheapest(c, strict) for c in categories if c not in OPTIONAL)

    def _best(self, category: C, parts: Sequence[Part]) -> Part:
        if category in SUPPORT:
            # 성능에 직접 영향이 적은 부품은 비싼 것보다 많이 팔리는 것을 고른다
            return min(parts, key=lambda p: (p.popularity_rank, p.price))

        prefer_x3d = self.req.prefer_x3d and category is C.CPU

        def key(p: Part) -> tuple[bool, int, int]:
            return (prefer_x3d and bool(p.specs.get("x3d")), p.price, -p.popularity_rank)

        return max(parts, key=key)

    # --- 선택 ------------------------------------------------------------
    def minimum_total(self) -> int:
        """권장 사양을 포기하더라도 구성 가능한 최소 금액 (호환성은 무시한 근사치)."""
        return self._reserve(self.order, strict=False)

    def build(self) -> list[QuoteItem]:
        allocations = {c: int(self.budget * self.profile.ratios[c]) for c in self.order}
        items: list[QuoteItem] = []
        spent = 0
        carry = 0

        for i, category in enumerate(self.order):
            allowance = allocations[category] + carry
            max_affordable = self.budget - spent - self._reserve(self.order[i + 1 :])
            if category in (C.CPU, C.GPU):
                allowance = int(allowance * self.core_scale)
            cap = min(allowance, max_affordable)

            compatible = [
                p for p in self.candidates.get(category, []) if self._viable(category, p, self.chosen)
            ]
            meets = [p for p in compatible if _meets(category, p, self.req)]

            allocated = allocations[category]
            part = self._pick(category, meets, cap, max_affordable, allocated)
            if part is None:
                part = self._pick(category, compatible, cap, max_affordable, allocated)
                if part is not None:
                    self.relaxed = True
                    self.warnings.append(_requirement_warning(category, self.req))
            if part is None:
                if category in OPTIONAL:
                    self.warnings.append(
                        f"{category.label}는 예산 안에서 고르지 못해 기본 쿨러 사용을 가정했습니다."
                    )
                    carry = allowance
                    continue
                raise RecommendationError(
                    f"예산 안에서 앞서 고른 부품과 호환되는 {category.label}를 찾지 못했습니다. "
                    "예산을 늘리거나 부품 데이터를 갱신해 보세요."
                )

            self.chosen[category] = part
            items.append(QuoteItem(category, part, allocations[category]))
            spent += part.price
            carry = allowance - part.price

        return items

    def _pick(
        self, category: C, parts: Sequence[Part], cap: int, max_affordable: int, allocated: int
    ) -> Part | None:
        """배정 예산(cap) 안에서 최선, 없으면 전체 예산이 허락하는 가장 싼 것."""
        if category in SUPPORT:
            # 이월된 돈은 쓰지 않고(업그레이드 몫), 배정액 규모에 맞는 급(절반 이상)에서 먼저 찾는다
            limit = min(cap, allocated)
            own = [p for p in parts if p.price <= limit]
            tier = [p for p in own if p.price >= limit * SUPPORT_TIER_FLOOR]
            if own:
                return self._best(category, tier or own)
        within_cap = [p for p in parts if p.price <= cap]
        if within_cap:
            return self._best(category, within_cap)
        within_budget = [p for p in parts if p.price <= max_affordable]
        if within_budget:
            return min(within_budget, key=lambda p: (p.price, p.popularity_rank))
        return None

    # --- 업그레이드 -------------------------------------------------------
    def upgrade(self, items: list[QuoteItem]) -> list[str]:
        notes: list[str] = []
        core = self.profile.core
        other = C.CPU if core is C.GPU else C.GPU
        for category in (core, other):
            current = self.chosen.get(category)
            if current is None:
                continue
            leftover = self.budget - sum(p.price for p in self.chosen.values())
            others = {c: p for c, p in self.chosen.items() if c is not category}
            options = [
                p
                for p in self.candidates.get(category, [])
                if current.price < p.price <= current.price + leftover
                and self._viable(category, p, others)
                and _meets(category, p, self.req)
                and not check_build({**others, category: p})
            ]
            if not options:
                continue
            better = self._best(category, options)
            self.chosen[category] = better
            for item in items:
                if item.category is category:
                    item.part = better
            notes.append(f"남은 예산으로 {category.label}를 한 단계 올렸습니다.")
        return notes


CORE_SCALES = (1.0, 0.9, 0.8, 0.7, 0.6)


def _build_best(
    profile: Profile, budget: int, candidates: Mapping[C, Sequence[Part]]
) -> tuple[_Builder, list[QuoteItem]]:
    """CPU/GPU가 예산을 너무 먹어 최소 사양(램 32GB 등)을 못 맞추면 CPU/GPU 몫을 줄여 다시 짠다.
    줄인 만큼 남은 돈은 이후 업그레이드 단계에서 CPU/GPU로 돌아간다."""
    first: tuple[_Builder, list[QuoteItem]] | None = None
    last_error: RecommendationError | None = None
    for scale in CORE_SCALES:
        builder = _Builder(profile, budget, candidates, core_scale=scale)
        try:
            items = builder.build()
        except RecommendationError as e:
            last_error = e
            continue
        if not builder.relaxed:
            return builder, items
        first = first or (builder, items)
    if first is not None:
        return first
    assert last_error is not None
    raise last_error


def recommend(
    purpose: Purpose,
    budget: int,
    candidates: Mapping[C, Sequence[Part]],
    genre: GameGenre | None = None,
) -> Quote:
    if budget <= 0:
        raise RecommendationError("예산을 입력해 주세요.")
    if purpose is not Purpose.GAMING:
        genre = None

    profile = get_profile(purpose, genre)
    builder = _Builder(profile, budget, candidates)

    missing = [c.label for c in builder.order if c not in OPTIONAL and not candidates.get(c)]
    if missing:
        raise RecommendationError(
            f"부품 데이터가 없습니다: {', '.join(missing)}. "
            "먼저 `pcquote crawl` 또는 `pcquote seed-sample`을 실행하세요."
        )

    minimum = builder.minimum_total()
    if budget < minimum:
        raise RecommendationError(
            f"예산 {budget:,}원으로는 구성할 수 없습니다. "
            f"현재 부품 데이터 기준 최소 약 {minimum:,}원이 필요합니다."
        )

    builder, items = _build_best(profile, budget, candidates)
    upgrade_notes = builder.upgrade(items)

    quote = Quote(purpose=purpose, genre=genre, budget=budget, profile=profile, items=items)
    if profile.note:
        quote.notes.append(profile.note)
    quote.notes.extend(upgrade_notes)
    quote.warnings.extend(builder.warnings)
    quote.warnings.extend(check_build(quote.parts()))
    return quote
