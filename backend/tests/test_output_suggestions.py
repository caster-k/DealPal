"""Regression proof for the December laptop output report; no live stock claims."""
from copy import deepcopy

import pytest

from app.catalog import search
from app.schemas import Specs
from app.scrapers import ApprovedJsonLdAdapter, Source
from app.understanding import interpret, processor_matches, discovery_query


def laptop(title):
    facts = interpret(title)
    return {'id': title, 'title': title, 'category': facts['category'],
            'brand': facts['brand'], 'family': facts['family'], 'model_number': None,
            'condition': 'new', 'lowest_price': 150000,
            'specs': {k: facts.get(k) for k in Specs.model_fields}}


@pytest.mark.parametrize('tier,model,other', [
    ('Core Ultra 5', 'Intel Core Ultra 5 125H', 'Core Ultra 7 155H'),
    ('Core Ultra 7', 'Core Ultra 7 155U', 'Core i7'),
    ('Core Ultra 9', 'Core Ultra 9 185H', 'Core 9 270H'),
    ('Core 5', 'Core 5 210H', 'Core Ultra 5 125H'),
    ('Core 7', 'Core 7 240H', 'Core i7'),
    ('Ryzen AI 5', 'AMD Ryzen AI 5 340', 'Ryzen 5 7535HS'),
    ('Ryzen AI 7', 'Ryzen AI 7 350', 'Ryzen 7 8845HS'),
    ('Ryzen AI 9', 'Ryzen AI 9 HX 370', 'Ryzen AI 7 350'),
])
def test_new_cpu_tiers_are_filters_not_model_words(tier, model, other):
    parsed = interpret('Lenovo Yoga 7 ' + tier)
    assert parsed['processor'] == tier.upper()
    assert parsed['title_terms'] == []
    assert discovery_query('Lenovo Yoga 7 ' + tier) == 'Lenovo YOGA 7'
    assert processor_matches(tier, model)
    assert not processor_matches(tier, other)


@pytest.mark.parametrize('title,cpu', [
    ('ASUS Zenbook 14 Core Ultra 7 - 155H', 'CORE ULTRA 7 155H'),
    ('Lenovo ThinkPad T14 Core Ultra 7 – 155U', 'CORE ULTRA 7 155U'),
    ('HP Victus Intel Core i5 13th Gen 13420H', 'I5-13420H'),
    ('Lenovo Legion 5i Intel Core i7 14th Gen 14650HX', 'I7-14650HX'),
])
def test_cpu_title_formats(title, cpu):
    parsed = interpret(title)
    assert parsed['processor'] == cpu
    assert not parsed['title_terms']


@pytest.mark.parametrize('storage', ['512GB M.2 SSD', '512GB Gen4 SSD', '512GB PCIe NVMe Storage'])
def test_unified_memory_storage_qualifiers_and_encoded_quotes(storage):
    parsed = interpret('Apple MacBook Air M3 16GB Unified Memory ' + storage + ' 13.6&quot;')
    assert parsed['ram_gb'] == 16
    assert parsed['storage_gb'] == 512
    assert parsed['display_inches'] == 13.6
    assert parsed['title_terms'] == []


@pytest.mark.parametrize('family', ['Dell G15', 'Dell G16'])
def test_dell_gaming_laptops_are_devices(family):
    assert interpret(family + ' i7-13650HX')['category'] == 'laptop'
    assert interpret(family + ' replacement battery')['category'] == 'accessory'


def test_unknown_secondary_specs_are_possible_but_conflicts_are_rejected():
    title = 'ASUS TUF A15 Ryzen 7 7735HS RTX 4060 16GB RAM 512GB SSD'
    row = laptop(title)
    query = title + ' 15.6 inch 144Hz'
    result = search([row], query, {})
    assert result['total'] == 1
    assert result['results'][0]['match'] == 'possible'
    assert any('confirm 144' in note for note in result['results'][0]['match_notes'])
    for field, value in [('refresh_hz', 60), ('display_inches', 14), ('ram_gb', 8), ('processor', None)]:
        wrong = deepcopy(row)
        wrong['specs'][field] = value
        assert search([wrong], query, {})['total'] == 0


@pytest.mark.parametrize('query,title', [
    ('Apple MacBook Air 15 M4 16GB RAM 512GB SSD 15.3 inch', 'Apple MacBook Air M4 16GB Unified Memory 512GB SSD 15.3-inch'),
    ('Apple MacBook Pro 16 M4 Pro 24GB RAM 512GB SSD 16.2 inch 120Hz', 'Apple MacBook Pro M4 Pro 24GB Unified Memory 512GB SSD 16.2”'),
])
def test_nominal_macbook_family_does_not_require_a_literal_size_token(query, title):
    parsed = interpret(query)
    assert not parsed['title_terms']
    row = laptop(title)
    result = search([row], query, {})
    assert result['total'] == 1
    assert result['results'][0]['match'] == 'possible'
    row['specs']['display_inches'] = 14.2
    assert search([row], query, {})['total'] == 0


def test_nominal_display_is_not_claimed_as_exact_measurement():
    row = laptop('Apple MacBook Air M3 16GB RAM 512GB SSD 13 inch')
    result = search([row], 'Apple MacBook Air 13 M3 16GB RAM 512GB SSD 13.6 inch', {})
    assert result['results'][0]['match'] == 'possible'
    assert any('display inches' in note for note in result['results'][0]['match_notes'])


def test_named_legion_variants_remain_distinct():
    for variant in ['Pro 5', 'Slim 5', '7i']:
        row = laptop('Lenovo Legion ' + variant + ' i7-14650HX')
        assert search([row], 'Lenovo Legion 5 i7', {})['total'] == 0


def test_single_cpu_query_has_a_same_family_alternative_with_difference():
    row = laptop('Lenovo ThinkPad E14 Core Ultra 5 125H')
    result = search([row], 'Lenovo ThinkPad E14 Core i5', {})
    assert result['total'] == 0
    assert len(result['alternatives']) == 1
    assert any('processor:' in note for note in result['alternatives'][0]['differences'])
    assert not search([row], 'Lenovo Yoga 7 Core i5', {})['alternatives']


def test_lower_memory_only_appears_as_same_family_near_miss_when_no_matches():
    row = laptop('HP Victus 15 Ryzen 5 7535HS RTX 2050 8GB RAM 512GB SSD')
    query = 'HP Victus 15 Ryzen 5 7535HS RTX 2050 16GB RAM 512GB SSD'
    result = search([row], query, {})
    assert result['total'] == 0
    assert any('ram gb: 8 vs requested 16' in note for note in result['alternatives'][0]['differences'])
    assert not search([row], query + ' under NPR 140000', {})['alternatives']
    exact = laptop(query)
    assert not search([row, exact], query, {})['alternatives']


def test_ranking_preserves_requested_cpu_gpu_and_capacity():
    adapter = ApprovedJsonLdAdapter(Source('test', 'Test', 'example.com', [], 'fixture', True))
    html = ''.join(f'<a href="/product/loq-i7-rtx-{gpu}-{ssd}">Lenovo LOQ i7 RTX {gpu} 16GB {ssd} SSD</a>'
                   for gpu, ssd in [('3050','512GB'), ('4050','512GB'), ('4060','1TB')])
    links = adapter.query_links(html, 'https://example.com/search', 'Lenovo LOQ i7 RTX 4060 16GB RAM 1TB SSD')
    assert links[0].endswith('4060-1TB')
