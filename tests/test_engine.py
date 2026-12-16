import pytest

from pcquote.crawler.categories import Category as C
from pcquote.recommender import GameGenre, Purpose, RecommendationError, recommend
from pcquote.recommender.compatibility import check_build
from pcquote.recommender.profiles import get_profile

ALL_CASES = [(Purpose.GAMING, g) for g in [None, *GameGenre]] + [
    (Purpose.EDITING, None),
    (Purpose.DEV, None),
    (Purpose.OFFICE, None),
]


@pytest.mark.parametrize(("purpose", "genre"), ALL_CASES)
def test_profile_ratios_sum_to_one(purpose, genre):
    assert sum(get_profile(purpose, genre).ratios.values()) == pytest.approx(1.0)


@pytest.mark.parametrize(("purpose", "genre"), ALL_CASES)
@pytest.mark.parametrize("budget", [1_200_000, 1_500_000, 2_500_000, 4_000_000])
def test_quote_is_valid(sample_candidates, purpose, genre, budget):
    q = recommend(purpose, budget, sample_candidates, genre)
    parts = q.parts()

    assert q.total <= budget
    assert check_build(parts) == []
    for required in (C.CPU, C.MAINBOARD, C.RAM, C.SSD, C.PSU, C.CASE):
        assert required in parts

    req = q.profile.requirements
    assert parts[C.RAM].specs["capacity_gb"] >= req.min_ram_gb
    assert parts[C.SSD].specs["capacity_gb"] >= req.min_ssd_gb
    if C.GPU in parts:
        assert parts[C.GPU].specs["vram_gb"] >= req.min_vram_gb
    assert q.warnings == []


def test_no_gpu_purposes_use_igpu_cpu(sample_candidates):
    for purpose in (Purpose.DEV, Purpose.OFFICE):
        parts = recommend(purpose, 1_000_000, sample_candidates).parts()
        assert C.GPU not in parts
        assert parts[C.CPU].specs["has_igpu"] is True


def test_genres_shift_budget(sample_candidates):
    budget = 1_500_000
    quotes = {g: recommend(Purpose.GAMING, budget, sample_candidates, g).parts() for g in GameGenre}

    rpg_gpu = quotes[GameGenre.AAA_RPG][C.GPU].price
    assert all(rpg_gpu >= q[C.GPU].price for q in quotes.values())

    sim_cpu = quotes[GameGenre.STRATEGY_SIM][C.CPU].price
    assert all(sim_cpu >= q[C.CPU].price for q in quotes.values())
    assert sim_cpu > quotes[GameGenre.AAA_RPG][C.CPU].price


def test_genre_minimum_specs(sample_candidates):
    parts = recommend(Purpose.GAMING, 1_500_000, sample_candidates, GameGenre.MMORPG).parts()
    assert parts[C.RAM].specs["capacity_gb"] >= 32


def test_strategy_prefers_x3d_when_affordable(sample_candidates):
    parts = recommend(Purpose.GAMING, 3_000_000, sample_candidates, GameGenre.STRATEGY_SIM).parts()
    assert parts[C.CPU].specs["x3d"] is True


def test_genre_ignored_for_non_gaming(sample_candidates):
    q = recommend(Purpose.OFFICE, 800_000, sample_candidates, GameGenre.FPS)
    assert q.genre is None


def test_budget_too_small(sample_candidates):
    with pytest.raises(RecommendationError, match="최소"):
        recommend(Purpose.GAMING, 300_000, sample_candidates)


def test_no_data():
    with pytest.raises(RecommendationError, match="부품 데이터가 없습니다"):
        recommend(Purpose.GAMING, 1_500_000, {})


def test_tight_budget_relaxes_requirement_with_warning(sample_candidates):
    q = recommend(Purpose.GAMING, 750_000, sample_candidates, GameGenre.AAA_RPG)
    assert q.total <= 750_000
    assert check_build(q.parts()) == []
    assert q.warnings  # 32GB 램 등 권장 사양을 못 맞췄다는 안내
