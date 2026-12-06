import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2] / 'Backend Services and AI Integration' / 'backend'
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from carbon_engine import calculate_co2
from gamification import evaluate_progress


def test_e2e_carbon_and_gamification_pipeline():
    car_co2 = calculate_co2('transport', 'car_petrol', 10, occupants=1)
    vegan_co2 = calculate_co2('food', 'vegan', 2)
    assert car_co2 == 1.92
    assert vegan_co2 == 1.10
    total = round(car_co2 + vegan_co2, 2)
    summaries = [{'date': '2026-12-06', 'totalKg': total, 'dailyBudgetKg': 5.0, 'logCount': 2}]
    progress = evaluate_progress({'dailyBudgetKg': 5.0, 'veganMealCount': 2, 'badges': []}, total, activity_date='2026-12-06', daily_summaries=summaries, as_of_date='2026-12-06')
    assert progress['isUnderBudget'] is True
    assert progress['streak'] == 1
    assert 'First Log' in progress['badges']
    assert 'Under Budget Hero' in progress['badges']
    assert 'Plant-Powered Day' in progress['badges']


def test_e2e_flask_health_and_cors_contract():
    app = create_app({'TESTING': True})
    client = app.test_client()
    res = client.get('/api/health', headers={'Origin': 'http://localhost:5173'})
    assert res.status_code == 200
    assert res.headers.get('Access-Control-Allow-Origin') == 'http://localhost:5173'

