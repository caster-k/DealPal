"""Regressions from suggestions/problem.md; synthetic catalog, no market claims."""
from copy import deepcopy

import pytest

from app.catalog import search
from app.understanding import interpret, discovery_query, family_matches, processor_matches, title_matches


@pytest.mark.parametrize('query,title', [
    ('vivobook', 'ASUS VivoBook 15 X1504VA'),
    ('dell inspiron', 'Dell Inspiron 14 Plus 7440'),
    ('thinkpad', 'Lenovo ThinkPad E14 Gen 7'),
    ('ideapad', 'Lenovo IdeaPad Slim 3i'),
    ('dell xps', 'Dell XPS 13'),
    ('msi katana', 'MSI Katana 15'),
    ('hp omen', 'HP Omen Transcend 14'),
    ('lenovo yoga', 'Lenovo Yoga Slim 7i'),
    ('lenovo legion', 'Lenovo Legion Pro 5'),
    ('acer nitro', 'Acer Nitro V 15'),
    ('lenovo ideapad slim 3', 'Lenovo IdeaPad Slim 3i'),
])
def test_broad_family_accepts_its_members(query, title):
    wanted, observed = interpret(query), interpret(title, shopper=False)
    assert wanted['family'] and observed['family']
    assert family_matches(wanted['family'], observed['family'])


@pytest.mark.parametrize('wanted,observed', [
    ('VIVOBOOK 14', 'VIVOBOOK 15'), ('THINKPAD E14', 'THINKPAD E16'),
    ('LEGION 5', 'LEGION PRO 5'), ('MACBOOK AIR', 'MACBOOK PRO'),
    ('TUF A15', 'TUF F15'), ('GALAXY S25', 'GALAXY S25 ULTRA'),
])
def test_explicit_model_and_variant_are_not_relaxed(wanted, observed):
    assert not family_matches(wanted, observed)


@pytest.mark.parametrize('query,field,value', [
    ('asus tuf a15 16gb', 'ram_gb', 16),
    ('lenovo loq rtx 4050 16gb', 'ram_gb', 16),
    ('hp victus rtx 3050 512gb', 'storage_gb', 512),
    ('macbook air 1tb', 'storage_gb', 1024),
])
def test_single_query_capacities_filter_specs_without_inventing_listing_facts(query, field, value):
    parsed = interpret(query)
    assert parsed[field] == value
    assert parsed['title_terms'] == []
    assert interpret(query, shopper=False)[field] is None
    row = {'id': 'right', 'title': discovery_query(query), 'category': 'laptop',
           'brand': parsed['brand'], 'family': parsed['family'], 'model_number': None,
           'condition': 'new', 'specs': {field: value, 'gpu': parsed['gpu']}, 'offers': []}
    wrong = deepcopy(row)
    wrong['id'] = 'wrong'
    wrong['specs'][field] = value // 2
    assert [p['id'] for p in search([row, wrong], query, {})['results']] == ['right']


@pytest.mark.parametrize('title', ['HP Pavilion 15', 'HP ProBook 450', 'HP EliteBook 840',
    'Lenovo ThinkBook 14', 'Lenovo V15', 'Dell Vostro 3520', 'ASUS ExpertBook B1',
    'Acer TravelMate P2', 'MSI Pulse 15', 'MSI Sword 16', 'MSI Crosshair 16'])
def test_missing_laptop_lines_support_capacity_shorthand(title):
    parsed = interpret(title + ' 16/512')
    assert parsed['category'] == 'laptop'
    assert (parsed['ram_gb'], parsed['storage_gb']) == (16, 512)


def test_cpu_generation_size_and_feature_terms():
    parsed = interpret('lenovo ideapad slim 3 i5 13th gen')
    assert parsed['processor'] == 'I5 GEN 13'
    assert parsed['title_terms'] == []
    assert processor_matches(parsed['processor'], 'Intel Core i5-13420H')
    assert not processor_matches(parsed['processor'], 'i5-12450H')
    assert not processor_matches(parsed['processor'], 'i7-13700H')
    assert not processor_matches(parsed['processor'], 'i5')
    parsed = interpret('asus tuf a15 15.6')
    assert parsed['display_inches'] == 15.6 and not parsed['title_terms']
    assert title_matches(['oled'], 'ASUS VivoBook 15 Intel Core i5-13420H 16GB RAM 15.6 OLED Display')
    assert not title_matches(['oled'], 'ASUS VivoBook 15 Intel Core i5-13420H 16GB RAM with free OLED monitor')
    assert not interpret('asus rog zephyrus g14')['title_terms']


@pytest.mark.parametrize('query,expected', [
    ('best laptop under 100k', 'laptop'),
    ('gaming laptop under 150k rtx 4050', 'RTX 4050 laptop'),
    ('dell g15 rtx 3050', 'DELL G15'),
])
def test_discovery_removes_budget_sentences_and_duplicate_brand(query, expected):
    assert discovery_query(query) == expected
