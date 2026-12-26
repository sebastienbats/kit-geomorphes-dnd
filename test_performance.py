#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TESTS DE CHARGE / OPTIMISATION — Kit Géomorphes Web v2.12
==========================================================
Mesure les performances sur différentes configurations :
  - Monde standard (baseline)
  - Monde plus grand (×4 surface)
  - Multi-continents (×4 continents)
  - Monde extrême (×16 total)
  - Simulation longue (20 ans)
  - Beaucoup de quêtes (100)

Métriques collectées :
  - Temps de génération par phase
  - Taille des fichiers JSON
  - Utilisation mémoire (tracemalloc)
  - Nombre d'objets créés
"""
import sys
import time
import json
import tracemalloc
import resource
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

# ===========================================================================
# UTILITAIRES DE MESURE
# ===========================================================================
class PerformanceTracker:
    """Tracker de performance pour une configuration."""
    
    def __init__(self, name: str):
        self.name = name
        self.start_time = time.time()
        self.phases = {}
        self.current_phase = None
        self.current_phase_start = None
        self.memory_start = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        tracemalloc.start()
    
    def start_phase(self, phase_name: str):
        if self.current_phase:
            self.end_phase()
        self.current_phase = phase_name
        self.current_phase_start = time.time()
    
    def end_phase(self):
        if self.current_phase:
            duration = time.time() - self.current_phase_start
            self.phases[self.current_phase] = duration
            self.current_phase = None
    
    def finish(self):
        if self.current_phase:
            self.end_phase()
        self.total_time = time.time() - self.start_time
        self.memory_end = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        self.memory_current = current
        self.memory_peak = peak
    
    def to_dict(self):
        return {
            "name": self.name,
            "total_time": self.total_time,
            "phases": self.phases,
            "memory_peak_mb": self.memory_peak / 1024 / 1024,
            "memory_current_mb": self.memory_current / 1024 / 1024,
            "memory_rss_kb": self.memory_end,
        }


def format_duration(seconds: float) -> str:
    """Formate une durée en secondes en format lisible."""
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.2f}s"
    else:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.1f}s"


def get_directory_size(path: Path) -> int:
    """Calcule la taille totale d'un répertoire en octets."""
    total = 0
    if path.exists():
        for f in path.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    return total


def print_header(title: str):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print('='*70)


def print_separator():
    print('-'*70)

# ===========================================================================
# CONFIGURATIONS DE TEST
# ===========================================================================
CONFIGURATIONS = [
    {
        "name": "Standard (baseline)",
        "continents_sizes": [{"w": 20, "h": 14, "royaumes": 4}],
        "n_continents": 1,
        "ans": 5,
        "nombre_quetes": 20,
        "description": "Monde de référence (280 hex continent, 4 royaumes)",
    },
    {
        "name": "Grand monde",
        "continents_sizes": [{"w": 40, "h": 28, "royaumes": 8}],
        "n_continents": 1,
        "ans": 5,
        "nombre_quetes": 40,
        "description": "Continent ×4 (1120 hex, 8 royaumes)",
    },
    {
        "name": "Multi-continents",
        "continents_sizes": [
            {"w": 20, "h": 14, "royaumes": 4},
            {"w": 20, "h": 14, "royaumes": 4},
            {"w": 20, "h": 14, "royaumes": 4},
            {"w": 20, "h": 14, "royaumes": 4},
        ],
        "n_continents": 4,
        "ans": 5,
        "nombre_quetes": 20,
        "description": "4 continents indépendants (×4 total)",
    },
    {
        "name": "Monde extrême",
        "continents_sizes": [
            {"w": 30, "h": 20, "royaumes": 6},
            {"w": 30, "h": 20, "royaumes": 6},
        ],
        "n_continents": 2,
        "ans": 5,
        "nombre_quetes": 50,
        "description": "2 grands continents (×4 surface totale)",
    },
    {
        "name": "Simulation longue",
        "continents_sizes": [{"w": 20, "h": 14, "royaumes": 4}],
        "n_continents": 1,
        "ans": 20,  # 20 ans au lieu de 5
        "nombre_quetes": 20,
        "description": "Monde standard avec 20 années simulées",
    },
]

# ===========================================================================
# TEST D'UNE CONFIGURATION
# ===========================================================================
def test_configuration(config: dict) -> dict:
    """Teste une configuration et retourne les métriques."""
    name = config["name"]
    print(f"\n{'='*70}")
    print(f"🧪 CONFIGURATION : {name}")
    print(f"   {config['description']}")
    print('='*70)
    
    tracker = PerformanceTracker(name)
    
    # 1. Création du monde
    tracker.start_phase("creation_monde")
    print(f"\n🔧 Création du monde ({config['n_continents']} continent(s))...")
    start = time.time()
    wid, jid, seed = S.submit_build(
        42,
        config["continents_sizes"],
        ans=config["ans"],
        name=f"PerfTest_{name.replace(' ', '_')}",
        n_continents=config["n_continents"]
    )
    print(f"   World ID: {wid}, Seed: {seed}")
    
    # Attendre la fin de la génération
    while True:
        job = S.get_job(jid)
        if job["status"] in ("done", "error"):
            break
        time.sleep(1)
    
    creation_time = time.time() - start
    tracker.phases["creation_monde"] = creation_time
    print(f"   ✅ Monde créé en {format_duration(creation_time)}")
    print(f"   Status: {job['status']}, Stage: {job['stage']}")
    
    if job["status"] == "error":
        print(f"   ❌ ERREUR : {job['stage']}")
        tracker.finish()
        return tracker.to_dict()
    
    # 2. Chargement du monde
    tracker.start_phase("chargement_monde")
    print(f"\n📂 Chargement du monde...")
    start = time.time()
    W = S.load_world(wid, 0)
    load_time = time.time() - start
    tracker.phases["chargement_monde"] = load_time
    print(f"   ✅ Chargé en {format_duration(load_time)}")
    
    # 3. Accès aux différentes couches
    tracker.start_phase("acces_couches")
    print(f"\n🔍 Accès aux couches de données...")
    
    start = time.time()
    fiches = S.get_fiches_heraldique(wid, 0)
    t_fiches = time.time() - start
    print(f"   Fiches héraldiques : {format_duration(t_fiches)} "
          f"({len(fiches.get('royaumes', []))} royaumes)")
    
    start = time.time()
    monde_dyn = S.get_monde_dynamique(wid, 0)
    t_dyn = time.time() - start
    print(f"   Monde dynamique : {format_duration(t_dyn)} "
          f"({len(monde_dyn.get('regions', {}))} régions)")
    
    start = time.time()
    cours = S.get_cours_royales(wid, 0)
    t_cours = time.time() - start
    print(f"   Cours royales : {format_duration(t_cours)} "
          f"({cours['meta']['nb_royaumes']} royaumes)")
    
    start = time.time()
    quetes = S.get_quetes(wid, 0)
    t_quetes = time.time() - start
    print(f"   Quêtes : {format_duration(t_quetes)} ({len(quetes)} quêtes)")
    
    tracker.phases["acces_couches"] = t_fiches + t_dyn + t_cours + t_quetes
    
    # 4. Opérations narratives
    tracker.start_phase("operations_narratives")
    print(f"\n📜 Opérations narratives...")
    
    start = time.time()
    texte = S.get_chronique_textuelle(wid, 0, style="annales_royales")
    t_chronique = time.time() - start
    print(f"   Chronique textuelle : {format_duration(t_chronique)} "
          f"({len(texte)} caractères)")
    
    start = time.time()
    resume = S.get_resume_cours_royales(wid, 0)
    t_resume = time.time() - start
    print(f"   Résumé cours royales : {format_duration(t_resume)} "
          f"({len(resume)} caractères)")
    
    tracker.phases["operations_narratives"] = t_chronique + t_resume
    
    # 5. Génération de quêtes supplémentaires
    tracker.start_phase("generation_quetes")
    print(f"\n📜 Génération de {config['nombre_quetes']} quêtes...")
    start = time.time()
    quetes_gen = S.generer_quetes_continent(wid, 0, nombre=config["nombre_quetes"])
    t_gen_quetes = time.time() - start
    tracker.phases["generation_quetes"] = t_gen_quetes
    print(f"   ✅ {len(quetes_gen)} quêtes générées en {format_duration(t_gen_quetes)}")
    
    # 6. Voyage enrichi
    tracker.start_phase("voyage_enrichi")
    print(f"\n🛤️  Voyage enrichi...")
    caps = W["pol_tactique"]["caps"]
    if len(caps) >= 2:
        start = time.time()
        voyage = S.voyage_enrichi(wid, caps[0], caps[1], 0)
        t_voyage = time.time() - start
        tracker.phases["voyage_enrichi"] = t_voyage
        print(f"   ✅ Voyage en {format_duration(t_voyage)} "
              f"({voyage['nb_rencontres']} rencontres, {voyage['nb_pnj']} PNJ)")
    else:
        print(f"   ⚠️  Pas assez de capitales pour un voyage")
        tracker.phases["voyage_enrichi"] = 0
    
    # 7. Mesure de l'espace disque
    tracker.start_phase("mesure_disque")
    world_path = S.WORLD_DIR / wid
    total_size = get_directory_size(world_path)
    tracker.phases["mesure_disque"] = 0
    print(f"\n💾 Espace disque utilisé : {total_size / 1024 / 1024:.2f} MB")
    
    # Détail par fichier
    files_info = []
    for f in sorted(world_path.rglob("*.json")):
        size = f.stat().st_size
        rel_path = f.relative_to(world_path)
        files_info.append((str(rel_path), size))
    
    print(f"   Fichiers JSON générés : {len(files_info)}")
    for path, size in files_info[:10]:
        print(f"      {path:40s} {size/1024:7.1f} KB")
    if len(files_info) > 10:
        print(f"      ... et {len(files_info) - 10} autres fichiers")
    
    tracker.finish()
    
    # Résumé
    print(f"\n📊 RÉSUMÉ : {name}")
    print_separator()
    print(f"   Temps total : {format_duration(tracker.total_time)}")
    print(f"   Mémoire peak : {tracker.memory_peak / 1024 / 1024:.1f} MB")
    print(f"   Espace disque : {total_size / 1024 / 1024:.2f} MB")
    print(f"   Phases :")
    for phase, duration in tracker.phases.items():
        if duration > 0:
            pct = duration / tracker.total_time * 100
            print(f"      {phase:30s} {format_duration(duration):>10s} ({pct:5.1f}%)")
    
    result = tracker.to_dict()
    result["disk_size_mb"] = total_size / 1024 / 1024
    result["files_count"] = len(files_info)
    return result

# ===========================================================================
# TEST DE STRESS : Accès concurrents
# ===========================================================================
def test_concurrent_access(wid: str, n_requests: int = 10) -> dict:
    """Teste l'accès concurrent au même monde."""
    print(f"\n{'='*70}")
    print(f"🔥 TEST DE STRESS : {n_requests} accès concurrents")
    print('='*70)
    
    from concurrent.futures import ThreadPoolExecutor
    
    def load_and_query(i):
        start = time.time()
        W = S.load_world(wid, 0)
        S.get_statistiques_dynamique(wid, 0)
        S.get_cours_royales(wid, 0)
        S.get_quetes(wid, 0)
        return time.time() - start
    
    start = time.time()
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(load_and_query, i) for i in range(n_requests)]
        results = [f.result() for f in futures]
    total_time = time.time() - start
    
    avg_time = sum(results) / len(results)
    min_time = min(results)
    max_time = max(results)
    
    print(f"   Temps total : {format_duration(total_time)}")
    print(f"   Temps moyen par requête : {format_duration(avg_time)}")
    print(f"   Min : {format_duration(min_time)} | Max : {format_duration(max_time)}")
    print(f"   Débit : {n_requests / total_time:.1f} req/s")
    
    return {
        "total_time": total_time,
        "avg_time": avg_time,
        "min_time": min_time,
        "max_time": max_time,
        "throughput": n_requests / total_time,
    }

# ===========================================================================
# RAPPORT FINAL
# ===========================================================================
def generate_report(results: list, stress_result: dict = None):
    """Génère un rapport de performance complet."""
    print_header("RAPPORT DE PERFORMANCE FINAL")
    
    print(f"\n📅 Date : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🧪 Nombre de configurations testées : {len(results)}")
    
    # Tableau comparatif
    print(f"\n{'Configuration':<25} {'Temps':>10} {'Mémoire':>10} {'Disque':>10} {'Fichiers':>10}")
    print('-'*70)
    for r in results:
        print(f"{r['name']:<25} "
              f"{format_duration(r['total_time']):>10} "
              f"{r['memory_peak_mb']:>8.1f}MB "
              f"{r['disk_size_mb']:>8.2f}MB "
              f"{r['files_count']:>10}")
    
    # Analyse des goulots d'étranglement
    print(f"\n🔍 ANALYSE DES GOULOTS D'ÉTRANGLEMENT")
    print_separator()
    
    # Agréger les temps par phase
    phase_totals = {}
    for r in results:
        for phase, duration in r["phases"].items():
            if phase not in phase_totals:
                phase_totals[phase] = []
            phase_totals[phase].append(duration)
    
    print(f"\n   Temps moyen par phase (toutes configurations) :")
    for phase, durations in sorted(phase_totals.items(), key=lambda x: -sum(x[1])/len(x[1])):
        avg = sum(durations) / len(durations)
        print(f"      {phase:30s} {format_duration(avg):>10}")
    
    # Recommandations
    print(f"\n💡 RECOMMANDATIONS D'OPTIMISATION")
    print_separator()
    
    recommendations = []
    
    # Analyser la création de monde
    creation_times = [r["phases"].get("creation_monde", 0) for r in results]
    avg_creation = sum(creation_times) / len(creation_times)
    if avg_creation > 30:
        recommendations.append({
            "priority": "HAUTE",
            "area": "Création de monde",
            "issue": f"Temps moyen élevé : {format_duration(avg_creation)}",
            "solution": "Générer les continents en parallèle (ThreadPool déjà utilisé, mais max_workers=2 pourrait être augmenté)",
        })
    
    # Analyser le chargement
    load_times = [r["phases"].get("chargement_monde", 0) for r in results]
    avg_load = sum(load_times) / len(load_times)
    if avg_load > 1:
        recommendations.append({
            "priority": "MOYENNE",
            "area": "Chargement monde",
            "issue": f"Temps moyen : {format_duration(avg_load)}",
            "solution": "Implémenter un cache LRU plus agressif et lazy loading pour monde_dynamique/cours_royales",
        })
    
    # Analyser l'espace disque
    disk_sizes = [r["disk_size_mb"] for r in results]
    avg_disk = sum(disk_sizes) / len(disk_sizes)
    if avg_disk > 50:
        recommendations.append({
            "priority": "BASSE",
            "area": "Stockage",
            "issue": f"Taille moyenne : {avg_disk:.1f} MB",
            "solution": "Compression gzip des fichiers JSON volumineux (grid, tables)",
        })
    
    # Analyser la mémoire
    memory_peaks = [r["memory_peak_mb"] for r in results]
    avg_memory = sum(memory_peaks) / len(memory_peaks)
    if avg_memory > 500:
        recommendations.append({
            "priority": "HAUTE",
            "area": "Mémoire",
            "issue": f"Pic moyen : {avg_memory:.1f} MB",
            "solution": "Streaming JSON au lieu de chargement complet, libération explicite des grilles non utilisées",
        })
    
    if not recommendations:
        recommendations.append({
            "priority": "INFO",
            "area": "Général",
            "issue": "Aucun goulot d'étranglement majeur détecté",
            "solution": "Le système est déjà bien optimisé pour les cas d'usage courants",
        })
    
    for i, rec in enumerate(recommendations, 1):
        print(f"\n   {i}. [{rec['priority']}] {rec['area']}")
        print(f"      Problème : {rec['issue']}")
        print(f"      Solution : {rec['solution']}")
    
    # Test de stress
    if stress_result:
        print(f"\n🔥 RÉSULTATS DU TEST DE STRESS")
        print_separator()
        print(f"   Débit : {stress_result['throughput']:.1f} requêtes/seconde")
        print(f"   Temps moyen : {format_duration(stress_result['avg_time'])}")
        print(f"   Temps min/max : {format_duration(stress_result['min_time'])} / "
              f"{format_duration(stress_result['max_time'])}")
        
        if stress_result["throughput"] < 5:
            print(f"\n   ⚠️  Débit faible. Recommandations :")
            print(f"      • Augmenter max_workers dans ThreadPoolExecutor")
            print(f"      • Ajouter un cache Redis/Memcached pour les mondes fréquemment accédés")
            print(f"      • Implémenter la pagination pour les endpoints volumineux")
    
    # Sauvegarder le rapport
    report = {
        "timestamp": datetime.now().isoformat(),
        "configurations": results,
        "stress_test": stress_result,
        "recommendations": recommendations,
    }
    
    report_path = ROOT / "data" / "performance_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 Rapport sauvegardé : {report_path}")
    print('='*70)
    
    return report

# ===========================================================================
# MAIN
# ===========================================================================
if __name__ == "__main__":
    import argparse
    
    ap = argparse.ArgumentParser(description="Tests de charge Kit Géomorphes Web")
    ap.add_argument("--quick", action="store_true", 
                    help="Mode rapide (seulement baseline + 1 config)")
    ap.add_argument("--stress", action="store_true",
                    help="Inclure le test de stress")
    ap.add_argument("--config", type=int, default=None,
                    help="Tester seulement une configuration spécifique (0-4)")
    args = ap.parse_args()
    
    print_header("TESTS DE CHARGE — Kit Géomorphes Web v2.12")
    
    # Sélection des configurations
    if args.config is not None:
        configs = [CONFIGURATIONS[args.config]]
    elif args.quick:
        configs = [CONFIGURATIONS[0], CONFIGURATIONS[2]]  # Baseline + Multi-continents
    else:
        configs = CONFIGURATIONS
    
    print(f"\n📋 {len(configs)} configuration(s) à tester :")
    for i, c in enumerate(configs):
        print(f"   {i+1}. {c['name']} — {c['description']}")
    
    # Exécution des tests
    results = []
    for config in configs:
        try:
            result = test_configuration(config)
            results.append(result)
        except Exception as e:
            print(f"\n❌ ERREUR lors du test '{config['name']}': {e}")
            import traceback
            traceback.print_exc()
    
    # Test de stress (optionnel)
    stress_result = None
    if args.stress and results:
        # Utiliser le premier monde créé pour le test de stress
        wid = None
        for w in S.list_worlds():
            if w["name"].startswith("PerfTest_"):
                wid = w["id"]
                break
        
        if wid:
            stress_result = test_concurrent_access(wid, n_requests=20)
    
    # Rapport final
    report = generate_report(results, stress_result)
    
    print(f"\n✅ Tests de charge terminés !")
    sys.exit(0)
