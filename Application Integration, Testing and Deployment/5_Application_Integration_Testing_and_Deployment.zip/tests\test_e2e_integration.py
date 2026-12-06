import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / 'Backend Services and AI Integration' / 'backend'
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from carbon_engine import calculate_co2
from gamification import evaluate_progress
from ai_service import generate_eco_recommendations


def test_e2e_transport_and_food_pipeline():
    car_co2 = calculate_co2('transport', 'car_petrol', 10, occupants=1)
    vegan_co2 = calculate_co2('food', 'vegan', 2)
    assert car_co2 == 1.92
    assert vegan_co2 == 1.10
    total = round(car_co2 + vegan_co2, 2)
    summaries = [{'date': '2026-12-06', 'totalKg': total, 'dailyBudgetKg': 5.0, 'logCount': 2}]
    progress = evaluate_progress({'dailyBudgetKg': 5.0, 'veganMealCount': 2, 'badges': []}, total, activity_date='2026-12-06', daily_summaries=summaries, as_of_date='2026-12-06')
    assert progress['isUnderBudget'] is True
    assert progress['streak'] == 1
    assert {'First Log', 'Under Budget Hero', 'Plant-Powered Day'}.issubset(set(progress['badges']))


def test_e2e_carpool_occupancy_reduction():
    solo = calculate_co2('transport', 'car_petrol', 20, occupants=1)
    carpool = calculate_co2('transport', 'car_petrol', 20, occupants=4)
    assert carpool == round(solo / 4, 2)


def test_e2e_multi_day_green_streak():
    summaries = [
        {'date': '2026-12-04', 'totalKg': 2.1, 'dailyBudgetKg': 5.0, 'logCount': 1},
        {'date': '2026-12-05', 'totalKg': 3.4, 'dailyBudgetKg': 5.0, 'logCount': 2},
        {'date': '2026-12-06', 'totalKg': 1.8, 'dailyBudgetKg': 5.0, 'logCount': 1},
    ]
    progress = evaluate_progress({'dailyBudgetKg': 5.0, 'veganMealCount': 0, 'badges': []}, 1.8, activity_date='2026-12-06', daily_summaries=summaries, as_of_date='2026-12-06')
    assert progress['streak'] == 3


def test_e2e_over_budget_detection():
    summaries = [{'date': '2026-12-06', 'totalKg': 8.5, 'dailyBudgetKg': 5.0, 'logCount': 1}]
    progress = evaluate_progress({'dailyBudgetKg': 5.0, 'veganMealCount': 0, 'badges': []}, 8.5, activity_date='2026-12-06', daily_summaries=summaries, as_of_date='2026-12-06')
    assert progress['isUnderBudget'] is False


def test_e2e_ai_recommendations_contract():
    logs = [{'category': 'transport', 'activityType': 'car_petrol', 'co2Kg': 4.8}]
    recs = generate_eco_recommendations(logs, 4.8, 5.0)
    assert isinstance(recs, list) and len(recs) >= 1
    assert 'title' in recs[0] and 'description' in recs[0]


def test_e2e_flask_health_and_cors_contract():
    app = create_app({'TESTING': True})
    client = app.test_client()
    res = client.get('/api/health', headers={'Origin': 'http://localhost:5173'})
    assert res.status_code == 200
    assert res.headers.get('Access-Control-Allow-Origin') == 'http://localhost:5173'

