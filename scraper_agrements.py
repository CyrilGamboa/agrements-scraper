#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script PDF Scraper avec détection identique au script original et suivi amélioré
"""

import os
import time
import random
import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime, timedelta
import pdfplumber
import shutil
from tkcalendar import Calendar
import tkinter as tk
from tkinter import ttk
from concurrent.futures import ThreadPoolExecutor
import json
import logging
from tqdm import tqdm
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('pdf_scraper.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
class Config:
    BASE_FOLDER = "PDFs"
    AGREEMENTS_FOLDER = "agréments"
    URBANISME_FOLDER = "agréments_code_urbanisme"
    DATE_FILE = "last_date.txt"
    CACHE_FILE = "pdf_cache.json"
    ANALYSIS_CACHE = "analysis_cache.json"
    EXECUTION_LOG = "execution_history.json"
    MAX_WORKERS = 3
    DOWNLOAD_TIMEOUT = 30
    MAX_RETRIES = 3
    DELAY_RANGE = (1, 3)

def load_analysis_cache():
    """Charger le cache des analyses de PDF"""
    try:
        if os.path.exists(Config.ANALYSIS_CACHE):
            with open(Config.ANALYSIS_CACHE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Erreur chargement cache analyse: {e}")
    return {}

def save_analysis_cache(cache):
    """Sauvegarder le cache des analyses"""
    try:
        with open(Config.ANALYSIS_CACHE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Erreur sauvegarde cache analyse: {e}")

def get_file_hash(filepath):
    """Calculer le hash MD5 d'un fichier pour détecter les changements"""
    try:
        import hashlib
        hash_md5 = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        logger.error(f"Erreur calcul hash pour {filepath}: {e}")
        return None

def is_file_already_analyzed(filepath, analysis_cache):
    """Vérifier si un fichier a déjà été analysé"""
    file_hash = get_file_hash(filepath)
    if not file_hash:
        return False
    
    # Vérifier si ce hash existe dans le cache
    return file_hash in analysis_cache

def load_cache():
    """Charger le cache des téléchargements"""
    try:
        if os.path.exists(Config.CACHE_FILE):
            with open(Config.CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Erreur chargement cache: {e}")
    return {}
    """Charger le cache des téléchargements"""
    try:
        if os.path.exists(Config.CACHE_FILE):
            with open(Config.CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Erreur chargement cache: {e}")
    return {}

def save_cache(cache):
    """Sauvegarder le cache"""
    try:
        with open(Config.CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Erreur sauvegarde cache: {e}")

def load_execution_history():
    """Charger l'historique des exécutions"""
    try:
        if os.path.exists(Config.EXECUTION_LOG):
            with open(Config.EXECUTION_LOG, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Erreur chargement historique: {e}")
    return {"executions": []}

def save_execution_history(history):
    """Sauvegarder l'historique des exécutions"""
    try:
        with open(Config.EXECUTION_LOG, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Erreur sauvegarde historique: {e}")

def get_last_execution_info():
    """Récupérer les informations de la dernière exécution"""
    history = load_execution_history()
    executions = history.get("executions", [])
    
    if executions:
        last_exec = executions[-1]
        return {
            "start_date": datetime.fromisoformat(last_exec["start_date"]),
            "end_date": datetime.fromisoformat(last_exec["end_date"]),
            "timestamp": datetime.fromisoformat(last_exec["timestamp"])
        }
    return None

def save_execution_info(start_date, end_date, results):
    """Sauvegarder les informations de l'exécution actuelle"""
    history = load_execution_history()
    
    execution_info = {
        "timestamp": datetime.now().isoformat(),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_downloaded": len(results.get("downloaded_files", [])),
        "total_with_agreements": len(results.get("agreements", [])),
        "total_with_urbanisme": len(results.get("urbanisme", []))
    }
    
    history["executions"].append(execution_info)
    
    # Garder seulement les 10 dernières exécutions
    if len(history["executions"]) > 10:
        history["executions"] = history["executions"][-10:]
    
    save_execution_history(history)

def select_date_with_tracking():
    """Interface de sélection de date avec suivi amélioré"""
    last_exec = get_last_execution_info()
    
    # Définir les dates par défaut
    if last_exec:
        # Proposer depuis le jour suivant la dernière exécution jusqu'à hier
        default_start = last_exec["end_date"] + timedelta(days=1)
        default_end = datetime.now() - timedelta(days=1)
        
        # Si la dernière exécution était hier ou plus récente, proposer aujourd'hui
        if default_start > default_end:
            default_start = datetime.now() - timedelta(days=1)
            default_end = datetime.now() - timedelta(days=1)
    else:
        # Premier lancement : proposer les 30 derniers jours
        default_end = datetime.now() - timedelta(days=1)
        default_start = default_end - timedelta(days=30)
    
    # Variables pour stocker les dates sélectionnées
    selected_start = default_start
    selected_end = default_end
    
    def on_validate():
        nonlocal selected_start, selected_end
        try:
            selected_start = datetime.strptime(cal_start.get_date(), "%d/%m/%Y")
            selected_end = datetime.strptime(cal_end.get_date(), "%d/%m/%Y")
            
            if selected_start > selected_end:
                tk.messagebox.showerror("Erreur", "La date de début doit être antérieure à la date de fin")
                return
            
            root.destroy()
        except Exception as e:
            tk.messagebox.showerror("Erreur", f"Erreur dans la sélection des dates: {e}")
    
    def on_use_defaults():
        nonlocal selected_start, selected_end
        selected_start = default_start
        selected_end = default_end
        root.destroy()
    
    # Interface Tkinter
    root = tk.Tk()
    root.title("📅 Sélection de la période de recherche")
    root.geometry("600x700")
    root.resizable(False, False)
    root.configure(bg='#f0f0f0')
    
    # Centrage
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - (600 // 2)
    y = (root.winfo_screenheight() // 2) - (700 // 2)
    root.geometry(f'600x700+{x}+{y}')
    
    # Titre
    title_frame = tk.Frame(root, bg='#f0f0f0')
    title_frame.pack(pady=15)
    
    tk.Label(title_frame, text="📋 Scraper PDF - Agréments", 
            font=("Arial", 16, "bold"), bg='#f0f0f0').pack()
    
    tk.Label(title_frame, text="Gestion intelligente des périodes de recherche", 
            font=("Arial", 12), bg='#f0f0f0', fg='#666').pack(pady=5)
    
    # Informations sur la dernière exécution
    if last_exec:
        info_frame = tk.Frame(root, bg='#e8f4f8', bd=2, relief='solid')
        info_frame.pack(pady=10, padx=20, fill='x')
        
        tk.Label(info_frame, text="📊 Dernière exécution", 
                font=("Arial", 11, "bold"), bg='#e8f4f8', fg='#2c5282').pack(pady=5)
        
        last_exec_text = f"Du {last_exec['start_date'].strftime('%d/%m/%Y')} au {last_exec['end_date'].strftime('%d/%m/%Y')}"
        last_exec_date = f"Effectuée le {last_exec['timestamp'].strftime('%d/%m/%Y à %H:%M')}"
        
        tk.Label(info_frame, text=last_exec_text, 
                font=("Arial", 10), bg='#e8f4f8').pack()
        tk.Label(info_frame, text=last_exec_date, 
                font=("Arial", 10), bg='#e8f4f8', fg='#666').pack(pady=(0, 5))
    else:
        info_frame = tk.Frame(root, bg='#fff3cd', bd=2, relief='solid')
        info_frame.pack(pady=10, padx=20, fill='x')
        
        tk.Label(info_frame, text="🆕 Première utilisation", 
                font=("Arial", 11, "bold"), bg='#fff3cd', fg='#856404').pack(pady=8)
    
    # Période proposée
    suggestion_frame = tk.Frame(root, bg='#d4edda', bd=2, relief='solid')
    suggestion_frame.pack(pady=10, padx=20, fill='x')
    
    tk.Label(suggestion_frame, text="💡 Période recommandée", 
            font=("Arial", 11, "bold"), bg='#d4edda', fg='#155724').pack(pady=5)
    
    suggested_period = f"Du {default_start.strftime('%d/%m/%Y')} au {default_end.strftime('%d/%m/%Y')}"
    tk.Label(suggestion_frame, text=suggested_period, 
            font=("Arial", 11), bg='#d4edda', fg='#155724').pack()
    
    tk.Label(suggestion_frame, text="(Mise à jour depuis la dernière exécution)", 
            font=("Arial", 9), bg='#d4edda', fg='#666').pack(pady=(0, 5))
    
    # Sélection manuelle
    manual_frame = tk.Frame(root, bg='#f0f0f0')
    manual_frame.pack(pady=15)
    
    tk.Label(manual_frame, text="🔧 Ou choisir une période personnalisée :", 
            font=("Arial", 11, "bold"), bg='#f0f0f0').pack(pady=5)
    
    # Calendriers
    dates_frame = tk.Frame(root, bg='#f0f0f0')
    dates_frame.pack(pady=10)
    
    # Date de début
    start_frame = tk.Frame(dates_frame, bg='#f0f0f0')
    start_frame.pack(side=tk.LEFT, padx=20)
    
    tk.Label(start_frame, text="📅 Date de début", 
            font=("Arial", 10, "bold"), bg='#f0f0f0').pack()
    
    cal_start = Calendar(start_frame, selectmode="day", date_pattern="dd/mm/yyyy",
                        font=("Arial", 9), borderwidth=1)
    cal_start.selection_set(default_start.date())
    cal_start.pack(pady=5)
    
    # Date de fin
    end_frame = tk.Frame(dates_frame, bg='#f0f0f0')
    end_frame.pack(side=tk.RIGHT, padx=20)
    
    tk.Label(end_frame, text="📅 Date de fin", 
            font=("Arial", 10, "bold"), bg='#f0f0f0').pack()
    
    cal_end = Calendar(end_frame, selectmode="day", date_pattern="dd/mm/yyyy",
                      font=("Arial", 9), borderwidth=1)
    cal_end.selection_set(default_end.date())
    cal_end.pack(pady=5)
    
    # Boutons
    button_frame = tk.Frame(root, bg='#f0f0f0')
    button_frame.pack(pady=25)
    
    tk.Button(button_frame, text="✅ Utiliser la période recommandée", 
             command=on_use_defaults, font=("Arial", 11, "bold"), 
             bg="#28a745", fg="white", padx=20, pady=8).pack(side=tk.LEFT, padx=5)
    
    tk.Button(button_frame, text="🔧 Valider la sélection manuelle", 
             command=on_validate, font=("Arial", 11), 
             bg="#007bff", fg="white", padx=20, pady=8).pack(side=tk.LEFT, padx=5)
    
    tk.Button(button_frame, text="❌ Annuler", command=root.destroy,
             font=("Arial", 11), bg="#dc3545", fg="white", 
             padx=20, pady=8).pack(side=tk.LEFT, padx=5)
    
    root.mainloop()
    
    return selected_start, selected_end

def generate_urls(start_date, end_date):
    """Générer les URLs avec les bons formats de mois"""
    month_mapping = {
        'january': 'Janvier', 'february': 'Fevrier', 'march': 'MARS',
        'april': 'Avril', 'may': 'Mai', 'june': 'Juin',
        'july': 'Juillet', 'august': 'Aout', 'september': 'Septembre',
        'october': 'Octobre', 'november': 'Novembre', 'december': 'Decembre'
    }
    
    base_url = "https://www.prefectures-regions.gouv.fr/ile-de-france/Documents-publications/Recueil-des-actes-administratifs/RAA-de-la-region-Ile-de-France-{year}/{month}/#titre"
    
    urls = []
    current_date = start_date.replace(day=1)
    end_month = end_date.replace(day=1)
    
    while current_date <= end_month:
        year = current_date.strftime("%Y")
        month_en = current_date.strftime("%B").lower()
        month_fr = month_mapping.get(month_en, month_en.capitalize())
        
        url = base_url.format(year=year, month=month_fr)
        urls.append(url)
        logger.info(f"URL générée: {url}")
        
        # Mois suivant
        if current_date.month == 12:
            current_date = current_date.replace(year=current_date.year + 1, month=1)
        else:
            current_date = current_date.replace(month=current_date.month + 1)
    
    return urls

def setup_driver():
    """Configuration du driver (Selenium Manager, sans undetected_chromedriver)"""
    options = Options()

    # Headless moderne (Chrome récent)
    options.add_argument("--headless=new")

    # Options de stabilité
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--log-level=3")

    # Tu peux garder ton user-agent si tu veux (pas obligatoire)
    options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )

    try:
        # IMPORTANT : Service() sans chemin => Selenium Manager gère le chromedriver
        driver = webdriver.Chrome(service=Service(), options=options)
        driver.set_page_load_timeout(60)
        return driver
    except Exception as e:
        logger.error(f"Erreur driver: {e}")
        return None

def get_pdf_links(url):
    """Récupérer les liens PDF"""
    logger.info(f"Accès à l'URL : {url}")
    
    for attempt in range(3):
        driver = None
        try:
            driver = setup_driver()
            if not driver:
                continue

            driver.get(url)
            # Attendre que des liens "link-download" soient présents (max 20s)
            WebDriverWait(driver, 20).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, "a.link-download")) > 0
            )
            soup = BeautifulSoup(driver.page_source, 'html.parser')

            base_url = "https://www.prefectures-regions.gouv.fr"
            
            pdf_urls = []
            for a in soup.find_all('a', class_='link-download'):
                href = a.get('href', '')
                if href.endswith('.pdf'):
                    full_url = base_url + href
                    pdf_urls.append(full_url)
            
            logger.info(f"{len(pdf_urls)} PDF trouvés sur {url}")
            return pdf_urls
                
        except Exception as e:
            logger.warning(f"Tentative {attempt + 1}/3 échouée pour {url}: {e}")
            if attempt < 2:
                time.sleep(random.uniform(5, 10))
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
    
    logger.error(f"Échec définitif pour {url}")
    return []

def download_pdf(url, folder, cache, max_retries=3):
    """Télécharger PDF avec cache"""
    filename = url.split('/')[-1]
    filepath = os.path.join(folder, filename)
    
    # Vérifier le cache
    if url in cache and os.path.exists(filepath):
        cached_size = cache[url].get('size', 0)
        current_size = os.path.getsize(filepath)
        if current_size == cached_size and current_size > 0:
            return {"status": "cached", "file": filepath, "filename": filename}
    
    os.makedirs(folder, exist_ok=True)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.prefectures-regions.gouv.fr/",
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=headers, stream=True, timeout=Config.DOWNLOAD_TIMEOUT)
            response.raise_for_status()
            
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            cache[url] = {
                'size': os.path.getsize(filepath),
                'timestamp': time.time()
            }
            
            logger.info(f"Téléchargé: {filename}")
            return {"status": "downloaded", "file": filepath, "filename": filename}
            
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(random.uniform(2, 5))
            else:
                logger.error(f"Échec téléchargement {filename}: {e}")
                return {"status": "error", "file": filepath, "filename": filename, "error": str(e)}
    
    return {"status": "failed", "file": filepath, "filename": filename}

def download_all_pdfs(pdf_data, cache):
    """Télécharger tous les PDF"""
    logger.info(f"Début du téléchargement de {len(pdf_data)} PDF...")
    
    downloaded_files = []
    stats = {"cached": 0, "downloaded": 0, "error": 0}
    
    batch_size = Config.MAX_WORKERS * 2
    
    with ThreadPoolExecutor(max_workers=Config.MAX_WORKERS) as executor:
        for i in tqdm(range(0, len(pdf_data), batch_size), desc="Lots de téléchargement"):
            batch = pdf_data[i:i+batch_size]
            futures = []
            
            for url, year, month in batch:
                folder = os.path.join(Config.BASE_FOLDER, year, month)
                future = executor.submit(download_pdf, url, folder, cache)
                futures.append(future)
            
            for future in futures:
                try:
                    result = future.result()
                    status = result["status"]
                    stats[status] = stats.get(status, 0) + 1
                    
                    if status in ["cached", "downloaded"]:
                        downloaded_files.append(result["file"])
                    
                    time.sleep(random.uniform(*Config.DELAY_RANGE))
                    
                except Exception as e:
                    logger.error(f"Erreur future: {e}")
                    stats["error"] = stats.get("error", 0) + 1
    
    logger.info(f"Résultats téléchargement: {stats['cached']} cachés, {stats['downloaded']} téléchargés, {stats['error']} erreurs")
    return downloaded_files

def synchronize_analysis_cache():
    """Synchroniser le cache d'analyse avec les fichiers déjà classés manuellement"""
    logger.info("Synchronisation du cache d'analyse avec les fichiers existants...")
    
    analysis_cache = load_analysis_cache()
    
    # Dictionnaires pour la conversion des mois
    mois_dict = {
        "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
        "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12
    }
    
    sync_count = 0
    
    # Scanner le dossier agréments
    if os.path.exists(Config.AGREEMENTS_FOLDER):
        logger.info(f"Scanner le dossier {Config.AGREEMENTS_FOLDER}...")
        for root, dirs, files in os.walk(Config.AGREEMENTS_FOLDER):
            for filename in files:
                if filename.endswith(".pdf"):
                    file_path = os.path.join(root, filename)
                    
                    # Calculer le hash du fichier
                    file_hash = get_file_hash(file_path)
                    if not file_hash:
                        continue
                    
                    # Si déjà en cache, ignorer
                    if file_hash in analysis_cache:
                        continue
                    
                    # Extraire année et mois du chemin
                    year, month = get_year_month_from_path(root)
                    if year is None or month is None:
                        continue
                    
                    # Ajouter au cache - ce fichier a des agréments
                    analysis_cache[file_hash] = {
                        'filename': filename,
                        'year': year,
                        'month': month,
                        'has_agreement': True,
                        'has_urbanisme': False,  # Sera mis à jour si trouvé dans le dossier urbanisme
                        'analyzed_date': datetime.now().isoformat(),
                        'sync_source': 'agreements_folder'
                    }
                    sync_count += 1
    
    # Scanner le dossier code urbanisme
    if os.path.exists(Config.URBANISME_FOLDER):
        logger.info(f"Scanner le dossier {Config.URBANISME_FOLDER}...")
        for root, dirs, files in os.walk(Config.URBANISME_FOLDER):
            for filename in files:
                if filename.endswith(".pdf"):
                    file_path = os.path.join(root, filename)
                    
                    # Calculer le hash du fichier
                    file_hash = get_file_hash(file_path)
                    if not file_hash:
                        continue
                    
                    # Extraire année et mois du chemin
                    year, month = get_year_month_from_path(root)
                    if year is None or month is None:
                        continue
                    
                    # Si déjà en cache depuis le dossier agréments, mettre à jour
                    if file_hash in analysis_cache:
                        analysis_cache[file_hash]['has_urbanisme'] = True
                        analysis_cache[file_hash]['sync_source'] = 'both_folders'
                    else:
                        # Nouveau fichier trouvé seulement dans urbanisme
                        analysis_cache[file_hash] = {
                            'filename': filename,
                            'year': year,
                            'month': month,
                            'has_agreement': True,  # S'il est dans urbanisme, il a forcément des agréments
                            'has_urbanisme': True,
                            'analyzed_date': datetime.now().isoformat(),
                            'sync_source': 'urbanisme_folder'
                        }
                        sync_count += 1
    
    # Sauvegarder le cache mis à jour
    save_analysis_cache(analysis_cache)
    
    logger.info(f"Synchronisation terminée: {sync_count} fichiers ajoutés au cache")
    return sync_count

def contains_terms(text, terms):
    """Fonction identique au script original"""
    return any(term in text for term in terms)
    """Fonction identique au script original"""
    return any(term in text for term in terms)

def get_year_month_from_path(path):
    """Fonction identique au script original"""
    try:
        parts = path.split(os.sep)
        year = parts[-2]
        month = parts[-1].lower()
        
        mois_dict = {
            "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
            "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12
        }
        
        return int(year), mois_dict[month]
    except (ValueError, KeyError, IndexError):
        return None, None

def process_pdfs_comprehensive_method(directory, start_date, end_date):
    """Traitement PDF avec analyse complète du contenu et cache intelligent"""
    
    # Charger le cache d'analyse
    analysis_cache = load_analysis_cache()
    
    # Dictionnaires de conversion des mois
    mois_dict = {
        "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
        "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12
    }
    
    num_to_month = {v: k for k, v in mois_dict.items()}
    
    # Termes de recherche pour la détection
    terms_agreements = ['agrément', 'agrement', 'agréments', 'agrements']
    code_urbanisme = 'code de l\'urbanisme'
    
    results = {"agreements": [], "urbanisme": []}
    
    # Compteurs pour le suivi
    total_files = 0
    analyzed_files = 0
    cached_files = 0
    skipped_files = 0
    
    for root, dirs, files in os.walk(directory):
        for filename in files:
            if filename.endswith(".pdf"):
                total_files += 1
                file_path = os.path.join(root, filename)
                
                # Extraire l'année et le mois du chemin AVANT de traiter
                year, month = get_year_month_from_path(root)
                if year is None or month is None:
                    continue
                
                # Vérifier si le fichier est dans la période sélectionnée
                try:
                    file_date = datetime(year, month, 1)
                    start_month = start_date.replace(day=1)
                    end_month = end_date.replace(day=1)
                    
                    if not (start_month <= file_date <= end_month):
                        skipped_files += 1
                        continue  # Ignorer les fichiers hors période
                except Exception as e:
                    logger.warning(f"Erreur validation date pour {filename}: {e}")
                    continue
                
                # Vérifier si le fichier a déjà été analysé
                file_hash = get_file_hash(file_path)
                if not file_hash:
                    continue
                
                # Si le fichier est déjà en cache, récupérer les résultats
                if file_hash in analysis_cache:
                    cached_files += 1
                    cached_result = analysis_cache[file_hash]
                    
                    # Restaurer les résultats depuis le cache
                    if cached_result.get('has_agreement', False):
                        results["agreements"].append({
                            'file': filename,
                            'year': cached_result['year'],
                            'month': cached_result['month'],
                            'path': file_path
                        })
                        
                        # S'assurer que le fichier est bien copié dans le dossier destination
                        year, month = cached_result['year'], cached_result['month']
                        month_name = num_to_month.get(month)
                        if month_name:
                            agreements_folder = os.path.join(Config.AGREEMENTS_FOLDER, str(year), month_name)
                            os.makedirs(agreements_folder, exist_ok=True)
                            dest_path = os.path.join(agreements_folder, filename)
                            if not os.path.exists(dest_path):
                                shutil.copy(file_path, dest_path)
                    
                    if cached_result.get('has_urbanisme', False):
                        results["urbanisme"].append({
                            'file': filename,
                            'year': cached_result['year'],
                            'month': cached_result['month'],
                            'path': file_path
                        })
                        
                        # S'assurer que le fichier est bien copié dans le dossier destination
                        year, month = cached_result['year'], cached_result['month']
                        month_name = num_to_month.get(month)
                        if month_name:
                            urbanisme_folder = os.path.join(Config.URBANISME_FOLDER, str(year), month_name)
                            os.makedirs(urbanisme_folder, exist_ok=True)
                            dest_path = os.path.join(urbanisme_folder, filename)
                            if not os.path.exists(dest_path):
                                shutil.copy(file_path, dest_path)
                    
                    continue
                
                # Fichier non analysé, procéder à l'analyse
                analyzed_files += 1
                try:
                    # Extraction complète du texte de toutes les pages
                    with pdfplumber.open(file_path) as pdf:
                        text = ""
                        for page in pdf.pages:  # Analyse de toutes les pages
                            text += page.extract_text() or ""

                    text = text.lower()
                        
                    month_name = num_to_month[month]
                    agreements_folder = os.path.join(Config.AGREEMENTS_FOLDER, str(year), month_name)
                    code_urbanisme_folder = os.path.join(Config.URBANISME_FOLDER, str(year), month_name)
                    os.makedirs(agreements_folder, exist_ok=True)
                    os.makedirs(code_urbanisme_folder, exist_ok=True)

                    # Analyser le contenu
                    has_agreement = contains_terms(text, terms_agreements)
                    has_urbanisme = code_urbanisme in text if has_agreement else False
                    
                    # Sauvegarder le résultat dans le cache
                    analysis_cache[file_hash] = {
                        'filename': filename,
                        'year': year,
                        'month': month,
                        'has_agreement': has_agreement,
                        'has_urbanisme': has_urbanisme,
                        'analyzed_date': datetime.now().isoformat()
                    }

                    # Vérification de la présence des termes recherchés
                    if has_agreement:
                        dest_path = os.path.join(agreements_folder, filename)
                        if not os.path.exists(dest_path):
                            shutil.copy(file_path, dest_path)
                        
                        results["agreements"].append({
                            'file': filename,
                            'year': year,
                            'month': month_name,
                            'path': file_path
                        })
                        
                        if has_urbanisme:
                            dest_path = os.path.join(code_urbanisme_folder, filename)
                            if not os.path.exists(dest_path):
                                shutil.copy(file_path, dest_path)
                            
                            results["urbanisme"].append({
                                'file': filename,
                                'year': year,
                                'month': month_name,
                                'path': file_path
                            })
                            logger.info(f"Copié dans agréments_code_urbanisme: {filename}")
                            
                except Exception as e:
                    logger.error(f"Erreur lors de la lecture de {filename}: {e}")
    
    # Sauvegarder le cache d'analyse
    save_analysis_cache(analysis_cache)
    
    # Afficher les statistiques d'analyse
    logger.info(f"Analyse terminée: {total_files} fichiers total, {skipped_files} ignorés (hors période), {analyzed_files} analysés, {cached_files} depuis le cache")
    
    return results

def check_cache_synchronization():
    """
    Vérifie si le cache d'analyse doit être synchronisé avec les
    fichiers déjà classés manuellement (première exécution ou cache vide).
    """
    # 1. Si le fichier de cache n'existe pas → synchronisation
    if not os.path.exists(Config.ANALYSIS_CACHE):
        logger.info("Cache d'analyse inexistant : synchronisation nécessaire.")
        return True

    # 2. Si le fichier existe mais est vide ou corrompu → synchronisation
    try:
        with open(Config.ANALYSIS_CACHE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not data:  # dictionnaire vide
            logger.info("Cache d'analyse vide : synchronisation nécessaire.")
            return True
    except Exception as e:
        logger.warning(f"Erreur de lecture du cache d'analyse : {e}")
        return True

    # Sinon, pas besoin
    return False


def main():
    """Fonction principale avec suivi amélioré"""
    logger.info("=== DÉMARRAGE SCRAPER PDF AVEC SUIVI AMÉLIORÉ ===")
    
    # Créer les dossiers
    for folder in [Config.BASE_FOLDER, Config.AGREEMENTS_FOLDER, Config.URBANISME_FOLDER]:
        os.makedirs(folder, exist_ok=True)
    
    cache = load_cache()
    
    # Vérifier si une synchronisation du cache d'analyse est nécessaire
    if check_cache_synchronization():
        synchronize_analysis_cache()
    
    try:
        # Sélection de la période avec suivi intelligent
        start_date, end_date = select_date_with_tracking()
        
        logger.info(f"Période sélectionnée: {start_date.date()} à {end_date.date()}")
        
        # Générer les URLs
        urls = generate_urls(start_date, end_date)
        logger.info(f"{len(urls)} URLs générées")
        
        # Récupérer tous les liens PDF
        all_pdf_data = []
        for url in urls:
            pdf_links = get_pdf_links(url)
            if pdf_links:
                year = url.split('/')[-3].split('-')[-1]
                month = url.split('/')[-2].lower()
                all_pdf_data.extend([[link, year, month] for link in pdf_links])
        
        logger.info(f"Total: {len(all_pdf_data)} PDF trouvés")
        
        if not all_pdf_data:
            logger.warning("Aucun PDF trouvé")
            return
        
        # Sauvegarder la liste
        df = pd.DataFrame(all_pdf_data, columns=["PDF URLs", "Année", "Mois"])
        df.to_excel("pdf_links_suivi.xlsx", index=False)
        logger.info("Liste sauvegardée dans pdf_links_suivi.xlsx")
        
        # Télécharger les PDF
        downloaded_files = download_all_pdfs(all_pdf_data, cache)
        save_cache(cache)
        
        if not downloaded_files:
            logger.warning("Aucun fichier téléchargé")
            return
        
        logger.info(f"{len(downloaded_files)} fichiers téléchargés")
        
        # Traiter avec la méthode complète d'analyse
        logger.info("Analyse des PDF avec méthode complète...")
        results = process_pdfs_comprehensive_method(Config.BASE_FOLDER, start_date, end_date)
        results["downloaded_files"] = downloaded_files
        
        # Statistiques finales
        total_with_agreements = len(results["agreements"])
        total_with_urbanisme = len(results["urbanisme"])
        
        print("\n" + "="*60)
        print("📊 RÉSULTATS FINAUX")
        print("="*60)
        print(f"📥 Total téléchargé: {len(downloaded_files)}")
        print(f"📋 Avec agréments: {total_with_agreements}")
        print(f"🏗️ Avec code urbanisme: {total_with_urbanisme}")
        print(f"📁 Période traitée: {start_date.strftime('%d/%m/%Y')} au {end_date.strftime('%d/%m/%Y')}")
        print("="*60)
        
        # Sauvegarder les résultats
        if results["agreements"]:
            results_df = pd.DataFrame(results["agreements"])
            results_df.to_excel("resultats_agrements_suivi.xlsx", index=False)
            logger.info("Résultats sauvegardés dans resultats_agrements_suivi.xlsx")
        
        # Enregistrer cette exécution dans l'historique
        save_execution_info(start_date, end_date, results)
        
        logger.info("=== PROCESSUS TERMINÉ AVEC SUCCÈS ===")
        
        # Afficher le résumé des dossiers créés
        print(f"\nVérifiez les dossiers suivants :")
        print(f"   • {Config.AGREEMENTS_FOLDER}/ (contient tous les PDF avec agréments)")
        print(f"   • {Config.URBANISME_FOLDER}/ (contient les PDF avec code urbanisme)")
        print(f"\nProchaine exécution recommandée : du {(end_date - timedelta(days=1)).strftime('%d/%m/%Y')} à aujourd'hui")
        
    except KeyboardInterrupt:
        logger.info("Processus interrompu par l'utilisateur")
        save_cache(cache)
    except Exception as e:
        logger.error(f"Erreur critique: {e}")
        save_cache(cache)

if __name__ == "__main__":
    main()
