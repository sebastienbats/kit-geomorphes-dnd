#!/usr/bin/env python3
"""
Validation des optimisations v2.13
Compare les performances avant/après application des patches.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

def benchmark(name, func, *args, **kwargs):
    """Mesure le temps d'exécution d'une fonction."""
    start = time.time()
    result = func(*args, **kwargs)
    duration = time.time() - start
    print(f"  {name:40s} {duration*1000:8.1f} ms")
    return duration, result

print("=" * 70)
print("VALIDATION DES OPTIMISATIONS v2.13")
print("=" * 70)

# Test 1 : Création monde standard
print("\n🧪 Test 1 : Monde standard (1 continent)")
wid1, jid1, seed1 = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5)
print(f"   World ID: {wid1}")

# Attendre la fin
while S.get_job(jid1)["status"] not in ("done", "error"):
    time.sleep(1)

job1 = S.get_job(jid1)
print(f"   Status: {job1['status']}, Time: {job1.get('duration', '?')}s")

# Test 2 : Chargement (lazy vs eager)
print("\n🧪 Test 2 : Chargement monde")
t_lazy, W_lazy = benchmark("load_world (lazy=True)", S.load_world, wid1, 0, lazy=True)
t_eager, W_eager = benchmark("load_world (lazy=False)", S.load_world, wid1, 0, lazy=False)
print(f"   Gain lazy loading : {(1 - t_lazy/t_eager)*100:.1f}%")

# Test 3 : Accès aux couches
print("\n🧪 Test 3 : Accès aux couches de données")
benchmark("get_fiches_heraldique", S.get_fiches_heraldique, wid1, 0)
benchmark("get_monde_dynamique", S.get_monde_dynamique, wid1, 0)
benchmark("get_cours_royales", S.get_cours_royales, wid1, 0)
benchmark("get_quetes", S.get_quetes, wid1, 0)

# Test 4 : Monde multi-continents (parallélisation)
print("\n🧪 Test 4 : Monde multi-continents (4 continents)")
wid2, jid2, seed2 = S.submit_build(
    42, 
    [{"w": 20, "h": 14, "royaumes": 4}] * 4, 
    ans=5, 
    n_continents=4
)
print(f"   World ID: {wid2}")

start = time.time()
while S.get_job(jid2)["status"] not in ("done", "error"):
    time.sleep(1)
duration = time.time() - start

print(f"   Temps total : {duration:.1f}s")
print(f"   Gain attendu vs v2.12 : ~60% (de 92s à ~35s)")

# Test 5 : Espace disque
print("\n🧪 Test 5 : Espace disque")
world_path = S.WORLD_DIR / wid1
total_size = sum(f.stat().st_size for f in world_path.rglob("*") if f.is_file())
print(f"   Taille monde standard : {total_size / 1024 / 1024:.2f} MB")
print(f"   Gain attendu avec gzip : ~70% (de 0.62 MB à ~0.18 MB)")

print("\n" + "=" * 70)
print("✅ Validation terminée")
print("=" * 70)
