# PDF Scraper — Agréments (Île-de-France)

Automatise la récupération, l’analyse et le classement des **PDF du Recueil des Actes Administratifs (RAA)** publiés par la préfecture d’Île-de-France. Le script identifie les documents contenant des **agréments** ainsi que ceux mentionnant le **Code de l’urbanisme** et les classe dans des dossiers dédiés.

---

## Sommaire
- [Fonctionnalités](#fonctionnalités)
- [Prérequis](#prérequis)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Arborescence générée](#arborescence-générée)
- [Configuration](#configuration)
- [Sorties & fichiers produits](#sorties--fichiers-produits)
- [Journalisation & caches](#journalisation--caches)
- [Dépannage](#dépannage)
- [Considérations légales](#considérations-légales)
- [Licence](#licence)

---

## Fonctionnalités
- Sélection de la période via une **UI Tkinter** (deux calendriers + **période recommandée** calculée depuis l’historique des exécutions).
- Génération des **URLs mensuelles** du site préfectoral, extraction des **liens PDF** et **téléchargement** (en-têtes HTTP, timeouts, retries).
- **Analyse complète** de chaque PDF (toutes les pages) avec `pdfplumber`, détection de mots-clés (agrément/agréments/agrement/agrements) et de la mention « code de l’urbanisme ».
- **Classement automatique** des documents pertinents dans :
  - `agréments/` (tous les PDF contenant des agréments),
  - `agréments_code_urbanisme/` (sous-ensemble mentionnant le Code de l’urbanisme).
- **Caches intelligents** pour éviter les re-téléchargements et re-analyses :
  - `pdf_cache.json` (taille/timestamp des téléchargements),
  - `analysis_cache.json` (hash MD5 + résultats d’analyse),
  - `execution_history.json` (périodes traitées et statistiques).
- Téléchargements **parallèles** via `ThreadPoolExecutor`.
- **Logs** structurés dans `pdf_scraper.log`.

---

## Prérequis
- **Python 3.8+**
- **Google Chrome** installé (utilisé en mode headless via `undetected-chromedriver`).
- Connexion Internet.

> Linux (Debian/Ubuntu) : si Tkinter manque, installer `python3-tk`.

---

## Installation
```bash
git clone <URL-de-ton-depot>
cd <repertoire-du-projet>
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Dépendances clés** (voir `requirements.txt`) : `undetected-chromedriver`, `selenium`, `beautifulsoup4`, `lxml`, `requests`, `pdfplumber`, `pandas`, `openpyxl`, `tkcalendar`, `tqdm`.

---

## Utilisation
```bash
python scraper_agrements.py
```
1. Choisir la période dans l’interface (ou utiliser la période recommandée).
2. Le script :
   - génère les URLs mensuelles,
   - récupère les liens PDF,
   - télécharge les fichiers,
   - analyse le texte intégral de chaque PDF,
   - copie les PDF pertinents dans les dossiers dédiés,
   - exporte des fichiers Excel récapitulatifs.

---

## Arborescence générée
```
.
├── PDFs/                        # Téléchargements
├── agréments/                   # PDF contenant des agréments
├── agréments_code_urbanisme/    # Sous-ensemble mentionnant le Code de l’urbanisme
├── pdf_links_suivi.xlsx         # Liste des PDF détectés
├── resultats_agrements_suivi.xlsx # Résultats d’analyse (si agréments trouvés)
├── pdf_scraper.log              # Logs applicatifs
├── pdf_cache.json               # Cache des téléchargements
├── analysis_cache.json          # Cache d’analyse (par hash MD5)
├── execution_history.json       # Historique des exécutions
└── last_date.txt                # Optionnel
```

---

## Configuration
Les paramètres sont centralisés dans la classe `Config` de `scraper_agrement.py` :

| Clé                  | Valeur par défaut             | Description |
|----------------------|-------------------------------|-------------|
| `BASE_FOLDER`        | `PDFs`                        | Dossier racine des téléchargements |
| `AGREEMENTS_FOLDER`  | `agréments`                   | Dossier des PDF contenant des agréments |
| `URBANISME_FOLDER`   | `agréments_code_urbanisme`    | Dossier des PDF mentionnant le Code de l’urbanisme |
| `DATE_FILE`          | `last_date.txt`               | Réservé/optionnel |
| `CACHE_FILE`         | `pdf_cache.json`              | Cache téléchargements (taille, timestamp) |
| `ANALYSIS_CACHE`     | `analysis_cache.json`         | Cache d’analyse des PDF (hash MD5 + flags) |
| `EXECUTION_LOG`      | `execution_history.json`      | Historique des exécutions |
| `MAX_WORKERS`        | `3`                           | Threads pour les téléchargements |
| `DOWNLOAD_TIMEOUT`   | `30`                          | Timeout HTTP (s) |
| `MAX_RETRIES`        | `3`                           | Tentatives de téléchargement |
| `DELAY_RANGE`        | `(1, 3)`                      | Pause aléatoire entre opérations |

> Pour modifier un paramètre, éditer la classe `Config`.

---

## Sorties & fichiers produits
- **Excel** :
  - `pdf_links_suivi.xlsx` — liste des URLs PDF détectées
  - `resultats_agrements_suivi.xlsx` — index des PDF contenant des agréments
- **Dossiers** : `agréments/` et `agréments_code_urbanisme/` avec copies des PDF pertinents.

---

## Journalisation & caches
- **Logs** : `pdf_scraper.log` (niveau INFO/ERROR, double handler fichier + console).
- **Caches** :
  - Téléchargements : `pdf_cache.json`
  - Analyses : `analysis_cache.json` (hash MD5 des fichiers, drapeaux `has_agreement`/`has_urbanisme`)
  - Historique : `execution_history.json` (périodes traitées, compteurs)
- **Synchronisation initiale** : au premier run, le script peut scanner `agréments/` et `agréments_code_urbanisme/` existants pour **alimenter le cache d’analyse** (évite de re-traiter les PDF déjà classés).

---

## Dépannage
- **Tkinter manquant** (Linux) : `sudo apt-get install python3-tk`.
- **Chrome/driver** : Chrome doit être installé localement ; `undetected-chromedriver` gère la compatibilité.
- **Aucun PDF détecté** : vérifier la période sélectionnée et la connectivité ; les liens sont extraits depuis les pages mensuelles de la préfecture.
- **Serveur sans affichage** : l’UI Tkinter requiert un display. Sur un serveur headless, utiliser un proxy d’affichage (`xvfb-run`) ou lancer le script sur une machine avec interface graphique.

---

## Considérations légales
Respecter les conditions d’utilisation du site source. Ce script est fourni à titre d’exemple ; l’éditeur n’est pas responsable de l’usage qui en est fait.

---
## 🧾 Auteur

**CyrilGamboa**  
[Github : https://github.com/CyrilGamboa ](#)

---
## 📬 Licence

MIT - libre d’utilisation avec attribution.


