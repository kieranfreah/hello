"""
Automatisation Excel Finance
-----------------------------
Lit 3 fichiers Excel (planning, baseline, factures), calcule les écarts
réel vs baseline, recalcule les prévisions futures et met à jour un onglet
"Prévisions" dans un fichier de sortie.

Usage:
    python finance_automation.py

Configurer les chemins et noms de colonnes dans la section CONFIG ci-dessous.
"""

import sys
from pathlib import Path
from datetime import date

import pandas as pd
import numpy as np
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------------------
# CONFIG — adapter selon la structure réelle de vos fichiers Excel
# ---------------------------------------------------------------------------

# Chemins des fichiers (modifier selon votre PC)
PLANNING_FILE   = r"C:\Users\SS7F1320\Documents\Finance\planning.xlsx"     # à adapter
BASELINE_FILE   = r"C:\Users\SS7F1320\Documents\Finance\baseline.xlsx"     # à adapter
FACTURES_FILE   = r"C:\Users\SS7F1320\Documents\Finance\factures.xlsx"     # à adapter
OUTPUT_FILE     = r"C:\Users\SS7F1320\Documents\Finance\previsions_output.xlsx"  # à adapter

# Pour tester en local avec les fichiers de démonstration, décommentez ces lignes :
# PLANNING_FILE   = "demo_data/planning.xlsx"
# BASELINE_FILE   = "demo_data/baseline.xlsx"
# FACTURES_FILE   = "demo_data/factures.xlsx"
# OUTPUT_FILE     = "demo_data/previsions_output.xlsx"

# Noms des onglets dans chaque fichier (laisser None pour le premier onglet)
PLANNING_SHEET  = None
BASELINE_SHEET  = None
FACTURES_SHEET  = None

# --- Colonnes du fichier Planning ---
PLAN_COL_TACHE      = "Tâche"          # Identifiant / nom de la tâche
PLAN_COL_PHASE      = "Phase"          # Phase du projet
PLAN_COL_DATE_DEB   = "Date début"     # Date de début prévue
PLAN_COL_DATE_FIN   = "Date fin"       # Date de fin prévue
PLAN_COL_BUDGET     = "Budget prévu"   # Budget alloué à la tâche

# --- Colonnes du fichier Baseline ---
BASE_COL_TACHE      = "Tâche"          # Doit correspondre à PLAN_COL_TACHE
BASE_COL_COUT_BASE  = "Coût baseline"  # Coût de référence

# --- Colonnes du fichier Factures ---
FACT_COL_TACHE      = "Tâche"          # Doit correspondre à PLAN_COL_TACHE
FACT_COL_DATE       = "Date facture"   # Date de la facture
FACT_COL_MONTANT    = "Montant HT"     # Montant hors taxe
FACT_COL_STATUT     = "Statut"         # Optionnel : "payée", "reçue", etc.

# Date de référence pour séparer passé / futur (par défaut : aujourd'hui)
DATE_REFERENCE = date.today()

# ---------------------------------------------------------------------------
# FIN CONFIG
# ---------------------------------------------------------------------------


def load_excel(path: str, sheet: str | None, label: str) -> pd.DataFrame:
    """Charge un onglet Excel en DataFrame, avec vérification d'existence."""
    p = Path(path)
    if not p.exists():
        print(f"[ERREUR] Fichier '{label}' introuvable : {path}")
        sys.exit(1)

    kwargs = {"sheet_name": sheet} if sheet else {"sheet_name": 0}
    df = pd.read_excel(p, **kwargs, engine="openpyxl")
    print(f"  [OK] {label} — {len(df)} lignes chargées depuis '{p.name}'")
    return df


def validate_columns(df: pd.DataFrame, required: list[str], label: str):
    missing = [c for c in required if c not in df.columns]
    if missing:
        print(f"[ERREUR] Colonnes manquantes dans '{label}' : {missing}")
        print(f"         Colonnes disponibles : {list(df.columns)}")
        sys.exit(1)


def compute_previsions(planning: pd.DataFrame,
                       baseline: pd.DataFrame,
                       factures: pd.DataFrame) -> pd.DataFrame:
    """
    Fusionne les trois sources et calcule :
      - coût_réel      : somme des factures par tâche
      - coût_baseline  : référence de départ
      - écart_absolu   : réel - baseline
      - écart_pct      : écart / baseline * 100
      - statut         : Passé / En cours / Futur
      - prévision_ajustée : budget_prévu * (1 + taux_dérive_global)
    """
    today = pd.Timestamp(DATE_REFERENCE)

    # Convertir les dates du planning
    planning[PLAN_COL_DATE_DEB] = pd.to_datetime(planning[PLAN_COL_DATE_DEB], dayfirst=True, errors="coerce")
    planning[PLAN_COL_DATE_FIN] = pd.to_datetime(planning[PLAN_COL_DATE_FIN], dayfirst=True, errors="coerce")

    # Coûts réels : agréger les factures par tâche
    cout_reel = (
        factures.groupby(FACT_COL_TACHE)[FACT_COL_MONTANT]
        .sum()
        .reset_index()
        .rename(columns={FACT_COL_TACHE: PLAN_COL_TACHE, FACT_COL_MONTANT: "Coût réel"})
    )

    # Fusion planning + baseline + coûts réels
    df = planning.merge(baseline[[BASE_COL_TACHE, BASE_COL_COUT_BASE]],
                        left_on=PLAN_COL_TACHE, right_on=BASE_COL_TACHE, how="left")
    df = df.merge(cout_reel, on=PLAN_COL_TACHE, how="left")

    # Renommer la colonne baseline pour clarté
    df = df.rename(columns={BASE_COL_COUT_BASE: "Coût baseline"})
    df["Coût réel"] = df["Coût réel"].fillna(0)
    df["Coût baseline"] = df["Coût baseline"].fillna(df[PLAN_COL_BUDGET])

    # Statut selon les dates
    def get_statut(row):
        fin = row[PLAN_COL_DATE_FIN]
        deb = row[PLAN_COL_DATE_DEB]
        if pd.isna(fin) or pd.isna(deb):
            return "Inconnu"
        if fin < today:
            return "Passé"
        if deb <= today <= fin:
            return "En cours"
        return "Futur"

    df["Statut"] = df.apply(get_statut, axis=1)

    # Écarts sur les tâches passées et en cours
    df["Écart absolu (€)"] = np.where(
        df["Statut"].isin(["Passé", "En cours"]),
        df["Coût réel"] - df["Coût baseline"],
        np.nan
    )
    df["Écart (%)"] = np.where(
        (df["Statut"].isin(["Passé", "En cours"])) & (df["Coût baseline"] != 0),
        (df["Coût réel"] - df["Coût baseline"]) / df["Coût baseline"] * 100,
        np.nan
    )

    # Taux de dérive global (moyenne des tâches passées avec baseline > 0)
    taches_passees = df[(df["Statut"] == "Passé") & (df["Coût baseline"] > 0)]
    if len(taches_passees) > 0:
        taux_derive = (taches_passees["Écart (%)"] / 100).mean()
    else:
        taux_derive = 0.0

    print(f"\n  Taux de dérive moyen (tâches passées) : {taux_derive:+.1%}")

    # Prévision ajustée pour les tâches futures
    df["Prévision ajustée (€)"] = np.where(
        df["Statut"] == "Futur",
        df[PLAN_COL_BUDGET] * (1 + taux_derive),
        np.where(
            df["Statut"].isin(["Passé", "En cours"]),
            df["Coût réel"],
            df[PLAN_COL_BUDGET]
        )
    )

    # Totaux
    totaux = {
        PLAN_COL_TACHE: "TOTAL",
        PLAN_COL_PHASE: "",
        PLAN_COL_DATE_DEB: pd.NaT,
        PLAN_COL_DATE_FIN: pd.NaT,
        PLAN_COL_BUDGET: df[PLAN_COL_BUDGET].sum(),
        "Coût baseline": df["Coût baseline"].sum(),
        "Coût réel": df["Coût réel"].sum(),
        "Écart absolu (€)": df["Écart absolu (€)"].sum(),
        "Écart (%)": np.nan,
        "Statut": "",
        "Prévision ajustée (€)": df["Prévision ajustée (€)"].sum(),
    }
    df = pd.concat([df, pd.DataFrame([totaux])], ignore_index=True)

    return df, taux_derive


def write_previsions_sheet(df: pd.DataFrame, taux_derive: float):
    """Écrit (ou met à jour) l'onglet 'Prévisions' dans OUTPUT_FILE."""
    output_path = Path(OUTPUT_FILE)

    # Charger le classeur existant ou en créer un nouveau
    if output_path.exists():
        wb = load_workbook(output_path)
    else:
        from openpyxl import Workbook
        wb = Workbook()
        # Supprimer la feuille par défaut vide
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    # Supprimer l'onglet Prévisions s'il existe déjà (pour le recréer proprement)
    if "Prévisions" in wb.sheetnames:
        del wb["Prévisions"]

    ws = wb.create_sheet("Prévisions")

    # --- Couleurs ---
    BLEU_HEADER  = PatternFill("solid", fgColor="1F4E79")
    GRIS_LIGNE   = PatternFill("solid", fgColor="D9E1F2")
    ORANGE_ALERTE = PatternFill("solid", fgColor="FCE4D6")
    VERT_OK      = PatternFill("solid", fgColor="E2EFDA")
    JAUNE_TOTAL  = PatternFill("solid", fgColor="FFF2CC")

    font_header = Font(color="FFFFFF", bold=True)
    font_total  = Font(bold=True)
    align_center = Alignment(horizontal="center")

    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # --- Titre ---
    ws.merge_cells("A1:L1")
    titre_cell = ws["A1"]
    titre_cell.value = f"Tableau de bord — Prévisions de coûts  |  Référence : {DATE_REFERENCE}  |  Dérive constatée : {taux_derive:+.1%}"
    titre_cell.font = Font(bold=True, size=13, color="1F4E79")
    titre_cell.alignment = align_center
    ws.row_dimensions[1].height = 24

    # --- En-têtes colonnes ---
    COLS = [
        PLAN_COL_TACHE,
        PLAN_COL_PHASE,
        PLAN_COL_DATE_DEB,
        PLAN_COL_DATE_FIN,
        PLAN_COL_BUDGET,
        "Coût baseline",
        "Coût réel",
        "Écart absolu (€)",
        "Écart (%)",
        "Statut",
        "Prévision ajustée (€)",
    ]
    for col_idx, col_name in enumerate(COLS, start=1):
        cell = ws.cell(row=2, column=col_idx, value=col_name)
        cell.fill = BLEU_HEADER
        cell.font = font_header
        cell.alignment = align_center
        cell.border = border

    # --- Données ---
    for row_idx, row_data in enumerate(df[COLS].itertuples(index=False), start=3):
        is_total = str(row_data[0]).upper() == "TOTAL"
        statut   = str(row_data[9]) if not is_total else ""

        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)

            # Nettoyer les NaT / nan pour Excel
            if value is pd.NaT or (isinstance(value, float) and np.isnan(value)):
                cell.value = None
            else:
                cell.value = value

            cell.border = border
            cell.alignment = Alignment(horizontal="center" if col_idx > 2 else "left")

            # Format numérique
            if col_idx in (5, 6, 7, 8, 11):   # colonnes monétaires
                cell.number_format = '#,##0.00 "€"'
            elif col_idx == 9:                 # colonne %
                cell.number_format = '+0.0%;-0.0%;0.0%'
                if cell.value is not None:
                    cell.value = cell.value / 100   # stocker comme décimal

            # Couleur de fond
            if is_total:
                cell.fill = JAUNE_TOTAL
                cell.font = font_total
            elif row_idx % 2 == 0:
                cell.fill = GRIS_LIGNE

            # Alerte dérive > 10 %
            if col_idx == 9 and cell.value is not None and not is_total:
                if abs(cell.value) > 0.10:
                    cell.fill = ORANGE_ALERTE
                elif cell.value <= 0:
                    cell.fill = VERT_OK

    # --- Largeurs de colonnes ---
    widths = [30, 18, 14, 14, 16, 16, 14, 18, 12, 12, 20]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # Figer la ligne d'en-tête
    ws.freeze_panes = "A3"

    wb.save(output_path)
    print(f"\n  [OK] Onglet 'Prévisions' mis à jour dans : {output_path}")


def main():
    print("=" * 60)
    print("  Automatisation Excel Finance")
    print(f"  Date de référence : {DATE_REFERENCE}")
    print("=" * 60)

    print("\n[1/4] Chargement des fichiers Excel...")
    planning = load_excel(PLANNING_FILE, PLANNING_SHEET, "Planning")
    baseline = load_excel(BASELINE_FILE, BASELINE_SHEET, "Baseline")
    factures = load_excel(FACTURES_FILE, FACTURES_SHEET, "Factures")

    print("\n[2/4] Validation des colonnes...")
    validate_columns(planning, [PLAN_COL_TACHE, PLAN_COL_PHASE, PLAN_COL_DATE_DEB,
                                 PLAN_COL_DATE_FIN, PLAN_COL_BUDGET], "Planning")
    validate_columns(baseline, [BASE_COL_TACHE, BASE_COL_COUT_BASE], "Baseline")
    validate_columns(factures, [FACT_COL_TACHE, FACT_COL_DATE, FACT_COL_MONTANT], "Factures")

    print("\n[3/4] Calcul des écarts et prévisions...")
    df_previsions, taux_derive = compute_previsions(planning, baseline, factures)

    nb_passees  = (df_previsions["Statut"] == "Passé").sum()
    nb_en_cours = (df_previsions["Statut"] == "En cours").sum()
    nb_futures  = (df_previsions["Statut"] == "Futur").sum()
    print(f"  Tâches passées : {nb_passees} | En cours : {nb_en_cours} | Futures : {nb_futures}")

    total_row = df_previsions[df_previsions[PLAN_COL_TACHE] == "TOTAL"].iloc[0]
    print(f"  Budget total prévu      : {total_row[PLAN_COL_BUDGET]:>12,.2f} €")
    print(f"  Baseline totale         : {total_row['Coût baseline']:>12,.2f} €")
    print(f"  Coût réel engagé        : {total_row['Coût réel']:>12,.2f} €")
    print(f"  Prévision totale ajustée: {total_row['Prévision ajustée (€)']:>12,.2f} €")

    print("\n[4/4] Écriture du fichier de sortie...")
    write_previsions_sheet(df_previsions, taux_derive)

    print("\n" + "=" * 60)
    print("  Terminé avec succès.")
    print("=" * 60)


if __name__ == "__main__":
    main()
