"""
Génère 3 fichiers Excel de démonstration pour tester finance_automation.py.
Lance ce script une seule fois, puis lance finance_automation.py.
"""

from pathlib import Path
import pandas as pd
from datetime import date, timedelta

OUTPUT_DIR = Path("demo_data")
OUTPUT_DIR.mkdir(exist_ok=True)

today = date.today()

# ---- Planning ----
planning = pd.DataFrame([
    {"Tâche": "T01", "Phase": "Phase 1", "Date début": today - timedelta(days=90), "Date fin": today - timedelta(days=61), "Budget prévu": 15000},
    {"Tâche": "T02", "Phase": "Phase 1", "Date début": today - timedelta(days=60), "Date fin": today - timedelta(days=31), "Budget prévu": 22000},
    {"Tâche": "T03", "Phase": "Phase 2", "Date début": today - timedelta(days=30), "Date fin": today + timedelta(days=15), "Budget prévu": 18000},
    {"Tâche": "T04", "Phase": "Phase 2", "Date début": today + timedelta(days=16), "Date fin": today + timedelta(days=60), "Budget prévu": 25000},
    {"Tâche": "T05", "Phase": "Phase 3", "Date début": today + timedelta(days=61), "Date fin": today + timedelta(days=120), "Budget prévu": 30000},
    {"Tâche": "T06", "Phase": "Phase 3", "Date début": today + timedelta(days=121), "Date fin": today + timedelta(days=180), "Budget prévu": 20000},
])
planning.to_excel(OUTPUT_DIR / "planning.xlsx", index=False)

# ---- Baseline ----
baseline = pd.DataFrame([
    {"Tâche": "T01", "Coût baseline": 14500},
    {"Tâche": "T02", "Coût baseline": 21000},
    {"Tâche": "T03", "Coût baseline": 17500},
    {"Tâche": "T04", "Coût baseline": 24000},
    {"Tâche": "T05", "Coût baseline": 29500},
    {"Tâche": "T06", "Coût baseline": 19000},
])
baseline.to_excel(OUTPUT_DIR / "baseline.xlsx", index=False)

# ---- Factures ----
factures = pd.DataFrame([
    # T01 — terminée, légère dérive +8%
    {"Tâche": "T01", "Date facture": today - timedelta(days=85), "Montant HT": 8000, "Statut": "payée"},
    {"Tâche": "T01", "Date facture": today - timedelta(days=70), "Montant HT": 7700, "Statut": "payée"},
    # T02 — terminée, dérive +15%
    {"Tâche": "T02", "Date facture": today - timedelta(days=55), "Montant HT": 13000, "Statut": "payée"},
    {"Tâche": "T02", "Date facture": today - timedelta(days=40), "Montant HT": 11200, "Statut": "payée"},
    # T03 — en cours, facture partielle
    {"Tâche": "T03", "Date facture": today - timedelta(days=20), "Montant HT": 9500, "Statut": "reçue"},
])
factures.to_excel(OUTPUT_DIR / "factures.xlsx", index=False)

print(f"Fichiers de démonstration créés dans : {OUTPUT_DIR.resolve()}")
print("  - planning.xlsx")
print("  - baseline.xlsx")
print("  - factures.xlsx")
print()
print("Modifiez ensuite les chemins dans finance_automation.py :")
print(f'  PLANNING_FILE = r"{(OUTPUT_DIR / "planning.xlsx").resolve()}"')
print(f'  BASELINE_FILE = r"{(OUTPUT_DIR / "baseline.xlsx").resolve()}"')
print(f'  FACTURES_FILE = r"{(OUTPUT_DIR / "factures.xlsx").resolve()}"')
print(f'  OUTPUT_FILE   = r"{(OUTPUT_DIR / "previsions_output.xlsx").resolve()}"')
