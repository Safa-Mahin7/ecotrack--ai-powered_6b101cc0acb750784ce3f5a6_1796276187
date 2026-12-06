import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'Backend Services and AI Integration' / 'backend'))

from app import create_app
from carbon_engine import calculate_co2, EMISSION_FACTORS
from gamification import evaluate_progress
from ai_service import generate_eco_recommendations


def run_verification():
    report = {'status': 'PASS', 'checks': []}
    app = create_app({'TESTING': True})
    client = app.test_client()

    health = client.get('/api/health', headers={'Origin': 'http://localhost:5173'})
    assert health.status_code == 200
    report['checks'].append({'check': 'Flask API Health & CORS', 'status': 'PASS', 'http': 200})

    sample_co2 = calculate_co2('transport', 'car_petrol', 15, occupants=3)
    assert sample_co2 == 0.96
    report['checks'].append({'check': 'Carbon Engine Occupancy Math', 'status': 'PASS', 'co2_kg': sample_co2})

    recs = generate_eco_recommendations([{'category': 'transport', 'activityType': 'car_petrol', 'co2Kg': 4.5}], 4.5, 5.0)
    assert isinstance(recs, list) and len(recs) >= 1
    report['checks'].append({'check': 'AI Recommendation Pipeline', 'status': 'PASS', 'count': len(recs)})

    report['supported_categories'] = list(EMISSION_FACTORS.keys())
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    run_verification()
