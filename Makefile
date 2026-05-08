install:
	pip install -r requirements.txt

data:
	python scripts/generate_sample_data.py

seed:
	python scripts/seed_db.py

train:
	python scripts/run_training.py

api:
	uvicorn app.main:app --reload

dashboard:
	streamlit run dashboard/streamlit_app.py

test:
	pytest -q
