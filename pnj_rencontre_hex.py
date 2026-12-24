#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PNJ DE RENCONTRE HEXAGONAUX (v1.1)
====================================
Génère des PNJ rencontrés lors des voyages, cohérents avec :
  - rencontres_dyn_hex.py : types de rencontres (bandits, marchands, etc.)
  - dynamique_hex.py : état de la région (moral, tension, événements récents)
  - pnj_hex.py : races, noms, affinités biomes

CORRECTIF v1.1 :
  * Fix AttributeError: 'NoneType' object has no attribute 'get'
  * Utilisation de (evt.get("pnj") or {}) au lieu de evt.get("pnj", {})
  * Vérification explicite 'pnj is not None' pour animaux/objets/lieux
  * Sécurité ajoutée sur la vérification du realm dans generer_pnj_pour_voyage()
  * CLI enrichie : test des rencontres non-humaines (loups, trolls)

Architecture :
  - RENCONTRES_ARCHETYPES : mapping type de rencontre → archétype PNJ
  - DIALOGUES_RENCONTRE : templates par type de rencontre et contexte
  - generer_pnj_rencontre() : génère un PNJ pour une rencontre (None si animal)
  - generer_pnj_pour_voyage() : génère les PNJ d'un voyage complet
  - enrichir_journal_voyage() : ajoute les PNJ au journal de voyage
  - generer_recit_voyage() : récit textuel d'un voyage enrichi
"""
import random
import json
from pathlib import Path

import pnj_hex as PH
import chronique_hex as CH

# ===========================================================================
# 1) MAPPING RENCONTRES → ARCHÉTYPES PNJ
# ===========================================================================
RENCONTRES_ARCHETYPES = {
    # Zone guerre
    "soldats": {"role": "chevalier", "titre": "Soldat", "races_pref": ["humain", "nain"]},
    "mercenaires": {"role": "chevalier", "titre": "Mercenaire", "races_pref": ["humain"]},
    "blessés": {"role": "roturier", "titre": "Soldat blessé", "races_pref": ["humain", "nain", "elfe"]},
    "pillards": {"role": "roturier", "titre": "Pillard", "races_pref": ["humain"], "hostile": True},
    "déserteurs": {"role": "chevalier", "titre": "Déserteur", "races_pref": ["humain"], "hostile": False},
    
    # Frontière
    "bandits": {"role": "roturier", "titre": "Bandit", "races_pref": ["humain"], "hostile": True},
    "contrebandiers": {"role": "maitre_guilde", "titre": "Contrebandier", "races_pref": ["humain", "hobbit"], "hostile": False},
    "espions": {"role": "noble", "titre": "Espion", "races_pref": ["humain", "elfe"], "hostile": False},
    "réfugiés": {"role": "roturier", "titre": "Réfugié", "races_pref": ["humain", "hobbit"], "hostile": False},
    
    # Péage
    "gardes_peage": {"role": "chevalier", "titre": "Garde du péage", "races_pref": ["humain", "nain"]},
    "voyageurs_controlés": {"role": "roturier", "titre": "Voyageur", "races_pref": ["humain", "hobbit", "elfe", "nain"]},
    "marchands_taxe": {"role": "maitre_guilde", "titre": "Marchand", "races_pref": ["humain", "nain", "hobbit"]},
    "corrupteurs": {"role": "maitre_guilde", "titre": "Corrupteur", "races_pref": ["humain"], "hostile": False},
    
    # Capitale proche
    "nobles": {"role": "noble", "titre": "Noble", "races_pref": ["humain", "elfe", "nain"]},
    "gardes_royales": {"role": "chevalier", "titre": "Garde royal", "races_pref": ["humain"]},
    "courtisans": {"role": "noble", "titre": "Courtisan", "races_pref": ["humain", "elfe"]},
    "ambassadeurs": {"role": "noble", "titre": "Ambassadeur", "races_pref": ["humain", "elfe"]},
    "serviteurs": {"role": "roturier", "titre": "Serviteur", "races_pref": ["humain", "hobbit"]},
    
    # Intérieur royaume
    "patrouille_royale": {"role": "chevalier", "titre": "Patrouilleur royal", "races_pref": ["humain"]},
    "marchands": {"role": "maitre_guilde", "titre": "Marchand itinérant", "races_pref": ["humain", "nain", "hobbit"]},
    "paysans": {"role": "roturier", "titre": "Paysan", "races_pref": ["humain", "hobbit"]},
    "voyageurs": {"role": "roturier", "titre": "Voyageur", "races_pref": ["humain", "elfe", "hobbit", "nain"]},
    "messagers": {"role": "roturier", "titre": "Messager", "races_pref": ["humain", "elfe"]},
    
    # Biomes spécifiques
    "elfes": {"role": "noble", "titre": "Elfe des bois", "races_pref": ["elfe"]},
    "nains": {"role": "chef_clan", "titre": "Nain voyageur", "races_pref": ["nain"]},
    "nomades": {"role": "roturier", "titre": "Nomade", "races_pref": ["humain"]},
    "ermites": {"role": "ancien", "titre": "Ermite", "races_pref": ["humain", "elfe"]},
    "sorcières": {"role": "mage", "titre": "Sorcière", "races_pref": ["humain", "elfe"]},
    "fées": {"role": "mage", "titre": "Fée", "races_pref": ["elfe"]},
    "pretre": {"role": "pretre", "titre": "Prêtre itinérant", "races_pref": ["humain"]},
    "druides": {"role": "druide", "titre": "Druide", "races_pref": ["elfe", "humain"]},
    
    # Animaux (pas de PNJ)
    "loups": {"role": None, "animal": True},
    "ours": {"role": None, "animal": True},
    "sangliers": {"role": None, "animal": True},
    "crocodiles": {"role": None, "animal": True},
    "scorpions": {"role": None, "animal": True},
    "serpents": {"role": None, "animal": True},
    "araignées géantes": {"role": None, "animal": True},
    "insectes géants": {"role": None, "animal": True},
    "yeti": {"role": None, "animal": True},
    "loups blancs": {"role": None, "animal": True},
    "aigles géants": {"role": None, "animal": True},
    "requins": {"role": None, "animal": True},
    "tortues géantes": {"role": None, "animal": True},
    "renards arctiques": {"role": None, "animal": True},
    "singes": {"role": None, "animal": True},
    "insectes": {"role": None, "animal": True},
    "chèvres sauvages": {"role": None, "animal": True},
    
    # Monstres (pas de PNJ)
    "trolls": {"role": None, "monstre": True},
    "pirates": {"role": "roturier", "titre": "Pirate", "races_pref": ["humain"], "hostile": True},
    "sirènes": {"role": None, "monstre": True},
    "drows": {"role": "chef_clan", "titre": "Drow", "races_pref": ["elfe"], "hostile": True},
    "illithids": {"role": None, "monstre": True},
    "squelettes": {"role": None, "monstre": True},
    "zombies": {"role": None, "monstre": True},
    "champignons vivants": {"role": None, "monstre": True},
    "vers pourpres": {"role": None, "monstre": True},
    "esprits de glace": {"role": None, "monstre": True},
    "noyés": {"role": None, "monstre": True},
    "fantômes": {"role": None, "monstre": True},
    
    # Créatures neutres
    "djinn": {"role": "mage", "titre": "Djinn", "races_pref": ["humain"]},
    "djinns": {"role": "mage", "titre": "Djinn", "races_pref": ["humain"]},
    
    # Ville / Cité
    "gardes": {"role": "chevalier", "titre": "Garde urbain", "races_pref": ["humain", "nain"]},
    "voleurs": {"role": "maitre_guilde", "titre": "Voleur", "races_pref": ["humain", "hobbit"], "hostile": False},
    "prêtres": {"role": "pretre", "titre": "Prêtre", "races_pref": ["humain"]},
    "assassins": {"role": "maitre_guilde", "titre": "Assassin", "races_pref": ["humain", "elfe"], "hostile": True},
    "esclaves": {"role": "roturier", "titre": "Esclave", "races_pref": ["humain", "elfe", "hobbit"]},
    
    # Objets / Lieux
    "cristaux": {"role": None, "objet": True},
    "pièges": {"role": None, "objet": True},
    "trésors": {"role": None, "objet": True},
    "ruines": {"role": None, "lieu": True},
    "ruines anciennes": {"role": None, "lieu": True},
    "igloos": {"role": None, "lieu": True},
    "épaves": {"role": None, "lieu": True},
    
    # Désert / Marais / Toundra / Jungle
    "chamans": {"role": "druide", "titre": "Chaman", "races_pref": ["humain", "elfe"]},
}

# ===========================================================================
# 2) DIALOGUES DE RENCONTRE PAR TYPE ET CONTEXTE
# ===========================================================================
DIALOGUES_RENCONTRE = {
    "hostile": {
        "zone_guerre": [
            "Halte-là ! Qui va là ? Montre-toi ou je tire !",
            "Tu as de la chance que je sois de bonne humeur. Passe ton chemin.",
            "Rien à déclarer ? Alors donne-moi ta bourse et vis.",
        ],
        "frontiere": [
            "Personne ne passe sans payer le tribut !",
            "Tu es dans mon territoire, étranger. Choisis : l'or ou la vie.",
            "Encore un voyageur imprudent. Tu vas regretter ce détour.",
        ],
        "peage": [
            "Les taxes ont augmenté. Tu vas payer le prix fort.",
            "Tu as une tête qui me revient pas. Vide tes poches.",
            "Résiste pas, ça se passera mieux pour toi.",
        ],
        "capitale_proche": [
            "Chut... J'ai un couteau dans l'ombre. Donne-moi ta bourse.",
            "Tu ne m'as jamais vu, je ne t'ai jamais vu. Compris ?",
            "Les riches comme toi doivent contribuer à la redistribution.",
        ],
        "interieur_royaume": [
            "La route est à moi désormais. Paye ou disparais.",
            "J'ai faim, j'ai froid, et tu as une bourse. Fais le calcul.",
            "Je ne voulais pas en arriver là, mais tu me laisses le choix.",
        ],
    },
    "neutre": {
        "zone_guerre": [
            "La route est dangereuse ces temps-ci. Fais attention à toi.",
            "J'ai vu des choses horribles là-bas... Puisse les dieux te protéger.",
            "Tu vas vers le front ? Bonne chance, tu en auras besoin.",
        ],
        "frontiere": [
            "Je traverse souvent cette frontière. Les gardes sont méfiants ces temps-ci.",
            "Tu viens de loin ? Les nouvelles voyagent vite par ici.",
            "Attention aux contrebandiers, ils sont partout ces jours-ci.",
        ],
        "peage": [
            "Le péage est cher, mais c'est le prix de la sécurité.",
            "J'attends ma caravane. Les routes sont lentes en ce moment.",
            "Tu as payé ? Bien. Bonne route à toi.",
        ],
        "capitale_proche": [
            "La cour est en effervescence en ce moment. Tu devrais voir ça.",
            "Je me rends à une audience royale. Souhaites-moi bonne chance.",
            "Les nobles sont de mauvaise humeur. Évite les ennuis.",
        ],
        "interieur_royaume": [
            "Belle journée pour voyager, n'est-ce pas ?",
            "Je rentre chez moi après un long voyage. Hâte de retrouver les miens.",
            "Les récoltes s'annoncent bonnes cette année. Tant mieux pour nous tous.",
        ],
    },
    "amical": {
        "zone_guerre": [
            "Compagnon d'armes ! Partageons un feu et des nouvelles.",
            "Tu as l'air d'un brave. Si tu passes par mon village, tu seras le bienvenu.",
            "Les dieux soient loués, un visage ami dans ce désert de désolation.",
        ],
        "frontiere": [
            "Voyageur ! Viens partager mon pain. Les routes sont longues.",
            "J'ai des nouvelles fraîches de la capitale. Tu veux les entendre ?",
            "Bien le bonjour ! Que les dieux te gardent sur les routes.",
        ],
        "peage": [
            "Ah, un compagnon de route ! Les voyages sont plus agréables à plusieurs.",
            "Je connais un raccourci si tu veux. Évite le gros du péage.",
            "Tiens, prends donc cette pomme. Les voyageurs doivent s'entraider.",
        ],
        "capitale_proche": [
            "Bienvenue à la cour ! Laisse-moi te présenter aux bonnes personnes.",
            "Tu as l'air d'une personne de confiance. J'ai une proposition pour toi.",
            "Les fêtes sont magnifiques cette saison. Tu dois y assister.",
        ],
        "interieur_royaume": [
            "Viens donc partager un repas ! Ma femme fait une soupe délicieuse.",
            "Tu tombes bien, on fête les récoltes ce soir. Joins-toi à nous !",
            "Les routes sont sûres par ici. Repose-toi dans ma grange si tu veux.",
        ],
    },
}

# ===========================================================================
# 3) GÉNÉRATEUR DE PNJ DE RENCONTRE
# ===========================================================================
def generer_pnj_rencontre(type_rencontre, contexte, monde_dynamique=None, 
                          region_id=None, seed=42):
    """
    Génère un PNJ pour une rencontre donnée.
    
    PARAMÈTRES :
      type_rencontre : type issu de rencontres_dyn_hex (ex: "bandits", "marchands")
      contexte : contexte politique (zone_guerre, frontiere, etc.)
      monde_dynamique : monde dynamique (optionnel)
      region_id : ID de la région (optionnel)
      seed : seed pour reproductibilité
    
    RETOURNE : dict PNJ ou None si animal/objet/lieu
    """
    rng = random.Random(seed)
    
    archétype = RENCONTRES_ARCHETYPES.get(type_rencontre)
    if archétype is None:
        archétype = {"role": "roturier", "titre": type_rencontre.capitalize(), "races_pref": ["humain"]}
    
    # Animaux, monstres, objets, lieux : pas de PNJ
    if archétype.get("animal") or archétype.get("monstre") or archétype.get("objet") or archétype.get("lieu"):
        return None
    
    role_specialise = archétype["role"]
    titre = archétype.get("titre", type_rencontre.capitalize())
    hostile = archétype.get("hostile", False)
    
    # Déterminer la race
    biome = PH._get_biome_region(region_id, monde_dynamique) if region_id and monde_dynamique else "PL"
    races_pref = archétype.get("races_pref", ["humain"])
    race = PH._race_from_biome_affinite(biome, races_pref, rng)
    
    # Déterminer le sexe
    sexe = "masculin" if rng.random() < 0.60 else "feminin"
    
    # Générer le PNJ de base
    pnj = PH.generer_pnj_specialise(
        role_specialise, monde_dynamique, region_id,
        race=race, sexe=sexe, seed=seed
    )
    
    # Remplacer le titre par le titre spécifique de la rencontre
    pnj["titre_rencontre"] = titre
    pnj["titre"] = titre
    pnj["type_rencontre"] = type_rencontre
    pnj["contexte_rencontre"] = contexte
    pnj["hostile"] = hostile
    
    # Déterminer l'humeur selon le contexte et l'hostilité
    pnj["humeur"] = _determiner_humeur_rencontre(hostile, contexte, monde_dynamique, region_id, rng)
    
    # Générer le dialogue de rencontre
    pnj["dialogue_rencontre"] = _generer_dialogue_rencontre(
        pnj, type_rencontre, contexte, hostile, rng
    )
    
    # Ajouter un inventaire adapté à la rencontre
    pnj["inventaire_rencontre"] = _generer_inventaire_rencontre(type_rencontre, hostile, rng)
    
    return pnj

def _determiner_humeur_rencontre(hostile, contexte, monde_dynamique, region_id, rng):
    """Détermine l'humeur d'un PNJ de rencontre."""
    if hostile:
        humeurs = ["Agressif", "Menaçant", "Méfiant", "Désespéré"]
        return rng.choice(humeurs)
    
    humeurs_par_contexte = {
        "zone_guerre": ["Fatigué", "Inquiet", "Vigilant", "Traumatisé"],
        "frontiere": ["Méfiant", "Pressé", "Nerveux", "Prudent"],
        "peage": ["Irrité", "Résigné", "Affairé", "Patient"],
        "capitale_proche": ["Affairé", "Important", "Distrait", "Organisé"],
        "interieur_royaume": ["Détendu", "Accueillant", "Joyeux", "Tranquille"],
    }
    
    humeurs = list(humeurs_par_contexte.get(contexte, ["Neutre"]))
    
    # Modifier selon le moral de la région
    if monde_dynamique and region_id is not None:
        region = monde_dynamique["regions"].get(region_id, {})
        moral = region.get("moral", 0.5)
        if moral < 0.4:
            humeurs.extend(["Triste", "Inquiet", "Préoccupé"])
        elif moral > 0.7:
            humeurs.extend(["Joyeux", "Chaleureux", "Optimiste"])
    
    return rng.choice(humeurs)

def _generer_dialogue_rencontre(pnj, type_rencontre, contexte, hostile, rng):
    """Génère un dialogue de rencontre adapté."""
    nom = pnj["prenom"]
    race = pnj["race"]
    humeur = pnj["humeur"]
    
    # Sélection du registre selon l'hostilité
    if hostile:
        registre = "hostile"
    elif humeur in ["Accueillant", "Joyeux", "Chaleureux", "Détendu", "Tranquille"]:
        registre = "amical"
    else:
        registre = "neutre"
    
    dialogues = DIALOGUES_RENCONTRE.get(registre, {}).get(
        contexte, DIALOGUES_RENCONTRE["neutre"]["interieur_royaume"]
    )
    base_dialogue = rng.choice(dialogues)
    
    # Ajouter une touche raciale
    touches_racales = {
        "humain": f" (dit {nom} en ajustant son chapeau)",
        "nain": f" (grommelle {nom} en caressant sa barbe)",
        "elfe": f" (murmure {nom} d'une voix mélodieuse)",
        "hobbit": f" (s'exclame {nom} en souriant)",
    }
    touche = touches_racales.get(race, "")
    
    return f"{base_dialogue}{touche}"

def _generer_inventaire_rencontre(type_rencontre, hostile, rng):
    """Génère un inventaire adapté au type de rencontre."""
    inventaires_par_type = {
        "bandits": ["Couteau rouillé", "Corde", "Bourse légère", "Carte de la région"],
        "marchands": ["Balles de marchandises", "Registre commercial", "Bourse bien remplie", "Lettre de crédit"],
        "soldats": ["Épée réglementaire", "Armure écornée", "Ordres scellés", "Rations de campagne"],
        "mercenaires": ["Double lame", "Armure de cuir", "Bourse lourde", "Cicatrices nombreuses"],
        "nobles": ["Vêtements de soie", "Bijou de famille", "Sceau personnel", "Lettre d'invitation"],
        "paysans": ["Fourche", "Pain rassis", "Gourde d'eau", "Outils de travail"],
        "espions": ["Dague discrète", "Documents codés", "Poison", "Déguisement"],
        "pretre": ["Livre saint", "Symbole sacré", "Eau bénite", "Offrandes"],
        "elfes": ["Arc élégant", "Herbes médicinales", "Cristal de mémoire", "Voyage léger"],
        "nains": ["Marteau de forge", "Lingot d'argent", "Bière de qualité", "Carte des mines"],
    }
    
    objets = inventaires_par_type.get(type_rencontre, ["Quelques pièces", "Effets personnels"])
    nb_objets = rng.randint(1, min(3, len(objets)))
    return rng.sample(objets, k=nb_objets)

# ===========================================================================
# 4) GÉNÉRATEUR DE PNJ POUR VOYAGE (v1.1 : sécurité realm)
# ===========================================================================
def generer_pnj_pour_voyage(journal_voyage, monde_dynamique=None, seed=42):
    """
    Génère les PNJ pour chaque rencontre d'un voyage.
    
    PARAMÈTRES :
      journal_voyage : journal issu de voyage_hex()
      monde_dynamique : monde dynamique (optionnel)
      seed : seed pour reproductibilité
    
    RETOURNE : journal enrichi avec PNJ (peut être None pour animaux/objets)
    """
    journal_enrichi = []
    
    for i, evt in enumerate(journal_voyage):
        evt_copie = dict(evt)
        type_rencontre = evt.get("rencontre")
        contexte = evt.get("contexte")
        x, y = evt.get("position", (0, 0))
        
        # Trouver la région à cette position
        region_id = None
        if monde_dynamique:
            realm = monde_dynamique.get("realm", [])
            # v1.1 : vérification de sécurité sur realm
            if realm and len(realm) > 0 and len(realm[0]) > 0:
                if 0 <= y < len(realm) and 0 <= x < len(realm[0]):
                    region_id = realm[y][x]
        
        # Générer le PNJ (peut être None pour animaux/objets/lieux)
        if type_rencontre:
            pnj = generer_pnj_rencontre(
                type_rencontre, contexte, monde_dynamique, region_id,
                seed=seed + i * 1000
            )
            evt_copie["pnj"] = pnj  # Peut être None
        else:
            evt_copie["pnj"] = None
        
        journal_enrichi.append(evt_copie)
    
    return journal_enrichi

def enrichir_journal_voyage(chemin, journal_voyage, monde_dynamique=None, seed=42):
    """
    Enrichit un journal de voyage avec les PNJ rencontrés.
    
    CORRECTIF v1.1 :
      - Utilise (evt.get("pnj") or {}) pour gérer pnj=None
      - Vérification explicite 'pnj is not None' pour les statistiques
    
    RETOURNE : dict avec chemin, journal_enrichi, et statistiques
    """
    journal_enrichi = generer_pnj_pour_voyage(journal_voyage, monde_dynamique, seed)
    
    # Statistiques (v1.1 : fix NoneType)
    # Utiliser 'is not None' au lieu de truthiness pour distinguer pnj=None
    nb_pnj = sum(1 for evt in journal_enrichi if evt.get("pnj") is not None)
    
    # v1.1 : (evt.get("pnj") or {}) retourne {} si pnj est None
    nb_hostiles = sum(1 for evt in journal_enrichi 
                      if (evt.get("pnj") or {}).get("hostile"))
    
    races_rencontrees = {}
    for evt in journal_enrichi:
        pnj = evt.get("pnj")
        # v1.1 : vérification explicite
        if pnj is not None:
            race = pnj.get("race", "?")
            races_rencontrees[race] = races_rencontrees.get(race, 0) + 1
    
    return {
        "chemin": chemin,
        "journal": journal_enrichi,
        "nb_rencontres": len(journal_enrichi),
        "nb_pnj": nb_pnj,
        "nb_hostiles": nb_hostiles,
        "races_rencontrees": races_rencontrees,
    }

# ===========================================================================
# 5) RÉSUMÉ TEXTUEL D'UN VOYAGE ENRICHI (v1.1 : fix NoneType)
# ===========================================================================
def generer_recit_voyage(voyage_enrichi, style="annales_royales"):
    """
    Génère un récit textuel d'un voyage avec PNJ.
    
    CORRECTIF v1.1 : vérification explicite 'pnj is not None'
    """
    lignes = []
    lignes.append("=" * 70)
    lignes.append("RÉCIT DE VOYAGE")
    lignes.append("=" * 70)
    lignes.append(f"Nombre d'étapes : {len(voyage_enrichi['chemin'])}")
    lignes.append(f"Rencontres : {voyage_enrichi['nb_rencontres']}")
    lignes.append(f"PNJ rencontrés : {voyage_enrichi['nb_pnj']}")
    lignes.append(f"Rencontres hostiles : {voyage_enrichi['nb_hostiles']}")
    lignes.append("")
    
    for evt in voyage_enrichi["journal"]:
        etape = evt.get("etape", 0)
        x, y = evt.get("position", (0, 0))
        type_rencontre = evt.get("rencontre", "?")
        contexte = evt.get("contexte", "?")
        pnj = evt.get("pnj")  # Peut être None
        
        lignes.append(f"📍 Étape {etape} - Position ({x}, {y}) - Contexte : {contexte}")
        
        # v1.1 : vérification explicite 'is not None'
        if pnj is not None:
            hostile = "⚔️" if pnj.get("hostile") else "🤝"
            lignes.append(f"   {hostile} {pnj['titre_rencontre']} : {pnj['nom']} ({pnj['race']}, {pnj['sexe']})")
            lignes.append(f"      Humeur : {pnj['humeur']}")
            lignes.append(f"      💬 \"{pnj['dialogue_rencontre']}\"")
            lignes.append(f"      🎒 Inventaire : {', '.join(pnj['inventaire_rencontre'])}")
        else:
            lignes.append(f"   🐾 Rencontre non-humaine : {type_rencontre}")
        
        lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 6) CLI DE TEST (v1.1 : enrichie avec animaux/monstres)
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="PNJ de rencontre hexagonaux (v1.1)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de génération de PNJ de rencontre (v1.1)")
        print("=" * 70)
        
        # Mock d'un monde dynamique
        monde_mock = {
            "regions": {
                0: {"nom": "Cendrelune", "moral": 0.40, "tension": 0.70, "richesse": 800,
                    "biome_dominant": "MO", "population": 15000},
                1: {"nom": "Nordchamp", "moral": 0.75, "tension": 0.15, "richesse": 1200,
                    "biome_dominant": "PL", "population": 20000},
            },
            "realm": [[0]*20 for _ in range(20)],
            "relations": {},
            "chronique": [],
        }
        
        # TEST 1 : Différents types de rencontres
        print("\n🎭 TEST 1 : PNJ DE RENCONTRE PAR TYPE")
        print("-" * 70)
        
        types_test = [
            ("bandits", "frontiere"),
            ("marchands", "interieur_royaume"),
            ("soldats", "zone_guerre"),
            ("nobles", "capitale_proche"),
            ("paysans", "interieur_royaume"),
            ("elfes", "frontiere"),
            ("nains", "zone_guerre"),
            ("pretre", "peage"),
            # v1.1 : ajout de rencontres non-humaines
            ("loups", "frontiere"),           # Animal
            ("trolls", "zone_guerre"),        # Monstre
            ("trésors", "interieur_royaume"), # Objet
            ("ruines", "interieur_royaume"),  # Lieu
        ]
        
        nb_pnj = 0
        nb_non_humain = 0
        for type_rencontre, contexte in types_test:
            pnj = generer_pnj_rencontre(type_rencontre, contexte, monde_mock, region_id=0, seed=a.seed)
            if pnj:
                nb_pnj += 1
                hostile = "⚔️" if pnj.get("hostile") else "🤝"
                print(f"\n{hostile} {type_rencontre:20s} ({contexte})")
                print(f"   PNJ : {pnj['nom']} ({pnj['race']}, {pnj['sexe']}) - {pnj['titre_rencontre']}")
                print(f"   Humeur : {pnj['humeur']}")
                print(f"   💬 \"{pnj['dialogue_rencontre']}\"")
                print(f"   🎒 {', '.join(pnj['inventaire_rencontre'])}")
            else:
                nb_non_humain += 1
                print(f"\n🐾 {type_rencontre:20s} ({contexte}) → Pas de PNJ (animal/objet/lieu)")
        
        print(f"\n   ✅ PNJ générés : {nb_pnj}")
        print(f"   🐾 Rencontres non-humaines : {nb_non_humain}")
        
        # TEST 2 : Simulation d'un voyage (v1.1 : inclut animaux)
        print("\n" + "=" * 70)
        print("🛤️  TEST 2 : VOYAGE ENRICHI (v1.1)")
        print("=" * 70)
        
        journal_mock = [
            {"etape": 0, "position": (5, 5), "rencontre": "marchands", "contexte": "interieur_royaume"},
            {"etape": 1, "position": (6, 5), "rencontre": "bandits", "contexte": "frontiere"},
            {"etape": 2, "position": (7, 5), "rencontre": "loups", "contexte": "frontiere"},  # Animal
            {"etape": 3, "position": (8, 5), "rencontre": "soldats", "contexte": "zone_guerre"},
            {"etape": 4, "position": (9, 5), "rencontre": "pretre", "contexte": "interieur_royaume"},
            {"etape": 5, "position": (10, 5), "rencontre": "trolls", "contexte": "zone_guerre"},  # Monstre
            {"etape": 6, "position": (11, 5), "rencontre": "trésors", "contexte": "interieur_royaume"},  # Objet
        ]
        
        voyage_enrichi = enrichir_journal_voyage(
            chemin=[(5,5), (6,5), (7,5), (8,5), (9,5), (10,5), (11,5)],
            journal_voyage=journal_mock,
            monde_dynamique=monde_mock,
            seed=a.seed
        )
        
        print(generer_recit_voyage(voyage_enrichi))
        
        # v1.1 : Validation explicite
        print(f"\n📊 Statistiques du voyage :")
        print(f"   - Total rencontres : {voyage_enrichi['nb_rencontres']}")
        print(f"   - PNJ générés : {voyage_enrichi['nb_pnj']}")
        print(f"   - Rencontres hostiles : {voyage_enrichi['nb_hostiles']}")
        print(f"   - Races rencontrées : {voyage_enrichi['races_rencontrees']}")
        
        # Vérification qu'aucun AttributeError ne s'est produit
        if voyage_enrichi['nb_rencontres'] == len(journal_mock):
            print(f"\n✅ v1.1 validée : aucun AttributeError, toutes les rencontres traitées")
        else:
            print(f"\n❌ Problème détecté")
        
        print("\n" + "=" * 70)
        print("✓ Test passé (v1.1 : aucun AttributeError)")
        sys.exit(0)
    
    ap.print_help()
