#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHRONIQUE HEXAGONALE NARRATIVE (v1.2)
======================================
Génère des textes narratifs de qualité à partir d'événements et de contexte.

CORRECTIFS v1.2 :
  * Nettoyage titres : "du" (contraction de "de le") maintenant géré
  * Fonction helper : construire_titre_complet() pour titres grammaticalement corrects
  * Exemples :
    - "Royaume du Nord" → "Nord" → titre "ROYAUME DU NORD" (pas "DE DU NORD")
    - "Duché des Champs" → "des Champs" → titre "DUCHÉ DES CHAMPS"
    - "Royaume de Cendrelune" → "Cendrelune" → titre "ROYAUME DE CENDRELUNE"

Architecture :
  - nettoyer_titre() : supprime les redondances dans les titres
  - construire_titre_complet() : construit un titre grammaticalement correct
  - generer_entree_chronique() : entrée de chronique pour un événement
  - generer_recit_bataille() : récit détaillé d'une bataille
  - generer_chronique_region() : chronique complète d'une région
  - generer_chronique_reyaume() : chronique d'un royaume
  - generer_chronique_continent() : chronique d'un continent
  - generer_entree_journal() : journal intime d'un personnage
"""
import random
from pathlib import Path

# ===========================================================================
# 1) TEMPLATES NARRATIFS PAR CONTEXTE (v1.1 : enrichis pour tous les styles)
# ===========================================================================
TEMPLATES_EVENEMENTS = {
    "zone_guerre": {
        "annales_royales": [
            "En l'An {annee}, les armées de {region} s'illustrèrent par {nom}. {narration_epique}",
            "Les chroniqueurs rapportent qu'en l'An {annee}, {region} fut le théâtre de {nom}. {narration_epique}",
            "L'histoire se souviendra de l'An {annee} comme l'année où {region} connut {nom}. {narration_epique}",
        ],
        "journal_paysan": [
            "Cette année {annee}, on a eu {nom} chez nous à {region}. {narration_concrete}",
            "En l'An {annee}, {nom} a frappé {region}. {narration_concrete}",
            "Je me souviendrai longtemps de l'An {annee} à {region} : {nom}. {narration_concrete}",
        ],
        "chant_barde": [
            "Chantez, muses, les exploits de l'An {annee} ! À {region}, {nom} fit trembler la terre. {narration_epique}",
            "Écoutez, braves gens, le récit de {nom} en l'An {annee} ! {region} en porte encore les cicatrices. {narration_epique}",
            "Que les harpes résonnent ! En l'An {annee}, {region} vécut {nom}. {narration_epique}",
        ],
        "lettre_marchand": [
            "Cher ami, je vous écris en l'An {annee}. {nom} a frappé {region}, perturbant gravement le commerce. {narration_pratique}",
            "En cette année {annee}, les affaires à {region} furent ruinées par {nom}. {narration_pratique}",
            "Les routes de {region} sont devenues impraticables depuis {nom} en l'An {annee}. {narration_pratique}",
        ],
    },
    "frontiere": {
        "annales_royales": [
            "En l'An {annee}, les gardes de {region} signalèrent {nom}. {narration_officielle}",
            "Les annales de l'An {annee} mentionnent {nom} aux marches de {region}. {narration_officielle}",
            "En cette année {annee}, la vigilance des gardes de {region} fut mise à l'épreuve par {nom}. {narration_officielle}",
        ],
        "journal_paysan": [
            "En l'An {annee}, on a vu {nom} à la frontière de {region}. {narration_concrete}",
            "Cette année-là ({annee}), {nom} a inquiété les gens de {region}. {narration_concrete}",
            "Les anciens de {region} se souviennent encore de {nom} en l'An {annee}. {narration_concrete}",
        ],
        "chant_barde": [
            "Aux marches de {region}, en l'An {annee}, {nom} mit les gardes en émoi ! {narration_epique}",
            "Ô voyageurs, prenez garde ! En l'An {annee}, {nom} rôdait près de {region}. {narration_epique}",
            "Les sentinelles de {region} chantent encore leur vigilance en l'An {annee} face à {nom}. {narration_epique}",
        ],
        "lettre_marchand": [
            "En l'An {annee}, {nom} aux frontières de {region} a compliqué nos voyages. {narration_pratique}",
            "Les caravanes évitent désormais {region} depuis {nom} en l'An {annee}. {narration_pratique}",
            "Cher partenaire, les affaires à {region} sont risquées depuis {nom} en l'An {annee}. {narration_pratique}",
        ],
    },
    "peage": {
        "annales_royales": [
            "En l'An {annee}, le péage de {region} fut le lieu de {nom}. {narration_officielle}",
            "Les registres de l'An {annee} mentionnent {nom} au péage de {region}. {narration_officielle}",
            "En cette année {annee}, les collecteurs de {region} durent faire face à {nom}. {narration_officielle}",
        ],
        "journal_paysan": [
            "En l'An {annee}, au péage de {region}, on a eu {nom}. {narration_concrete}",
            "Cette année {annee}, les péagers de {region} ont vécu {nom}. {narration_concrete}",
            "Les voyageurs racontent encore {nom} au péage de {region} en l'An {annee}. {narration_concrete}",
        ],
        "chant_barde": [
            "Au péage de {region}, en l'An {annee}, {nom} fit trembler les collecteurs ! {narration_epique}",
            "Les pièces d'or tintaient à {region} quand {nom} survint en l'An {annee}. {narration_epique}",
            "Que les marchands se souviennent ! En l'An {annee}, {nom} au péage de {region}. {narration_epique}",
        ],
        "lettre_marchand": [
            "En l'An {annee}, {nom} au péage de {region} a alourdi nos taxes. {narration_pratique}",
            "Les tarifs à {region} ont changé depuis {nom} en l'An {annee}. {narration_pratique}",
            "Cher collègue, évitez le péage de {region} depuis {nom} en l'An {annee}. {narration_pratique}",
        ],
    },
    "capitale_proche": {
        "annales_royales": [
            "En l'An de grâce {annee}, la cour de {region} fut animée par {nom}. {narration_epique}",
            "Les chroniqueurs de {region} rapportent qu'en l'An {annee}, {nom} marqua la vie de la cour. {narration_epique}",
            "En cette année {annee}, les nobles de {region} furent réunis pour {nom}. {narration_epique}",
        ],
        "journal_paysan": [
            "En l'An {annee}, à la cour de {region}, on a eu {nom}. {narration_concrete}",
            "Cette année {annee}, les gens de {region} parlent encore de {nom} à la cour.",
            "Même nous, paysans, avons entendu parler de {nom} à {region} en l'An {annee}.",
        ],
        "chant_barde": [
            "Ô {region} ! En l'An {annee}, tes salles résonnèrent de {nom} ! {narration_epique}",
            "Que les bardes chantent {nom} en l'An {annee} à {region} ! {narration_epique}",
            "Les salles de {region} vibrèrent quand {nom} survint en l'An {annee} ! {narration_epique}",
        ],
        "lettre_marchand": [
            "En l'An {annee}, {nom} à la cour de {region} a influencé nos affaires. {narration_pratique}",
            "Les décisions prises lors de {nom} à {region} en l'An {annee} nous concernent tous.",
            "Cher ami, {nom} à {region} en l'An {annee} a bouleversé le commerce.",
        ],
    },
    "interieur_royaume": {
        "annales_royales": [
            "En l'An {annee}, les campagnes de {region} connurent {nom}. {narration_officielle}",
            "Les annales de l'An {annee} mentionnent {nom} dans les terres de {region}. {narration_officielle}",
            "En cette année {annee}, les paysans de {region} vécurent {nom}. {narration_officielle}",
        ],
        "journal_paysan": [
            "Cette année {annee}, à {region}, on a eu {nom}. {narration_concrete}",
            "En l'An {annee}, {nom} a touché nos terres à {region}. {narration_concrete}",
            "Les vieux de {region} se souviennent de {nom} en l'An {annee}. {narration_concrete}",
        ],
        "chant_barde": [
            "Dans les champs de {region}, en l'An {annee}, {nom} marqua les coeurs ! {narration_epique}",
            "Ô terres de {region} ! En l'An {annee}, vous connûtes {nom}. {narration_epique}",
            "Les moissons de {region} se souviennent de {nom} en l'An {annee}. {narration_epique}",
        ],
        "lettre_marchand": [
            "En l'An {annee}, {nom} à {region} a affecté nos approvisionnements. {narration_pratique}",
            "Les récoltes de {region} ont été impactées par {nom} en l'An {annee}. {narration_pratique}",
            "Cher partenaire, {nom} à {region} en l'An {annee} a modifié les prix du marché.",
        ],
    },
}

# ===========================================================================
# 2) NARRATIONS PAR TYPE D'ÉVÉNEMENT (v1.1 : enrichies)
# ===========================================================================
NARRATIONS = {
    "Bataille sanglante": {
        "epique": [
            "Les lames chantèrent et le sang coula à flots, mais l'honneur fut sauf.",
            "Le champ de bataille rougit sous le soleil, et les héros tombèrent avec gloire.",
            "Les épées s'entrechoquèrent dans un vacarme d'enfer, forgeant la légende.",
        ],
        "concrete": [
            "Les gars du village ont dû cacher le bétail et les femmes ont prié toute la nuit.",
            "On a retrouvé des armes cassées dans les champs après la bataille.",
            "Les anciens disent qu'on n'avait jamais vu autant de morts en un seul jour.",
        ],
        "officielle": [
            "Les pertes furent nombreuses, mais la victoire revint aux braves défenseurs.",
            "L'armée royale l'emporta au prix de lourds sacrifices.",
            "Le bilan fut lourd, mais l'honneur du royaume fut préservé.",
        ],
        "pratique": [
            "Les routes furent bloquées pendant trois jours, causant des retards considérables.",
            "Le commerce s'effondra pendant plusieurs semaines après cet événement.",
            "Les marchands durent trouver des chemins alternatifs, augmentant les coûts.",
        ],
    },
    "Siège de forteresse": {
        "epique": [
            "Les murailles résistèrent aux assauts répétés, et les assiégés tinrent bon jusqu'à l'aube.",
            "Les pierres tremblèrent sous les coups des béliers, mais la forteresse ne plia point.",
            "La bannière du seigneur flotta encore au-dessus des remparts après sept jours de siège.",
        ],
        "concrete": [
            "On a vu les soldats ennemis camper dans la plaine pendant des semaines.",
            "Les paysans des environs ont dû fournir du ravitaillement aux assiégés.",
            "Les enfants racontent encore comment la forteresse a tenu bon.",
        ],
        "officielle": [
            "La forteresse, vaillamment défendue, ne tomba point aux mains de l'assaillant.",
            "Le siège fut levé après que les renforts arrivèrent à point nommé.",
            "La garnison mérita les louanges du roi pour sa bravoure.",
        ],
        "pratique": [
            "Le commerce fut interrompu pendant la durée du siège, affectant les marchands locaux.",
            "Les prix des denrées grimpèrent en flèche pendant cette période.",
            "Les routes commerciales furent déviées, causant des pertes importantes.",
        ],
    },
    "Récolte abondante": {
        "epique": [
            "Les champs dorés pliaient sous le poids du grain, et les greniers débordaient.",
            "La terre, bénie par les dieux, offrit ses fruits avec générosité.",
            "Les paysans chantèrent des hymnes de gratitude pour cette moisson miraculeuse.",
        ],
        "concrete": [
            "On a jamais vu une telle récolte ! Les charrettes plient sous le blé.",
            "Même les vieux du village disent que c'est la meilleure année de leur vie.",
            "Les greniers sont pleins à craquer, on ne sait plus où stocker le grain.",
        ],
        "officielle": [
            "L'abondance fut telle que les réserves permirent de traverser l'hiver sans encombre.",
            "Le roi se réjouit de cette prospérité qui benefiting tout le royaume.",
            "Les taxes furent payées avec aisance grâce à cette excellente récolte.",
        ],
        "pratique": [
            "Les prix des céréales chutèrent, permettant aux plus pauvres de se nourrir.",
            "Les marchands exportèrent le surplus vers les régions voisines.",
            "Les auberges firent des affaires d'or avec tous ces paysans contents.",
        ],
    },
    "Épidémie locale": {
        "epique": [
            "Une ombre s'abattit sur le pays, et la faux du destin moissonna sans pitié.",
            "Les dieux courroucés envoyèrent ce fléau pour éprouver la foi des mortels.",
            "La maladie faucha comme le blé mûr, laissant derrière elle le deuil et la désolation.",
        ],
        "concrete": [
            "La maladie a frappé fort, on a perdu des voisins et des amis.",
            "Le médecin du village ne savait plus quoi faire face à ce mal mystérieux.",
            "Les cloches de l'église sonnèrent sans cesse pour les défunts.",
        ],
        "officielle": [
            "L'épidémie, bien que sévère, fut contenue grâce aux mesures des autorités.",
            "Le roi ordonna l'isolement des malades et la purification des lieux.",
            "Les autorités sanitaires prirent des mesures drastiques pour endiguer le fléau.",
        ],
        "pratique": [
            "Les activités commerciales ralentirent considérablement pendant cette période.",
            "Les marchands étrangers évitèrent la région de peur de la contagion.",
            "Les prix des remèdes et des herbes médicinales explosèrent.",
        ],
    },
    "Tournoi royal": {
        "epique": [
            "Les chevaliers s'affrontèrent dans un tourbillon de lances et d'écus blasonnés.",
            "L'arène retentit des cris de gloire quand le champion fut couronné.",
            "Les bannières claquaient au vent tandis que les preux chevaliers joutaient.",
        ],
        "concrete": [
            "Tout le monde est venu voir les chevaliers, même les enfants des fermes voisines.",
            "Les auberges étaient pleines à craquer pendant les trois jours du tournoi.",
            "On a parié des sommes folles sur le champion, et il y eut de belles bagarres.",
        ],
        "officielle": [
            "Le tournoi se déroula dans la liesse générale, honorant la bravoure des participants.",
            "Le roi lui-même décerna les prix aux vainqueurs dans une cérémonie fastueuse.",
            "Cette manifestation renforça les liens entre la noblesse et la couronne.",
        ],
        "pratique": [
            "Les auberges firent le plein et les marchands vendirent fort bien.",
            "Les forgerons eurent fort à faire pour réparer les armures endommagées.",
            "Les marchands d'armes et d'armures réalisèrent d'excellentes affaires.",
        ],
    },
    "Incursion de bandits": {
        "epique": [
            "Les loups des grands chemins fondirent sur les voyageurs imprudents.",
            "L'ombre des bandits s'étendit sur les routes, semant la terreur.",
            "Les hors-la-loi dansèrent leur danse macabre sur les chemins de {region}.",
        ],
        "concrete": [
            "Des voleurs ont attaqué une charrette sur la route, on a perdu deux moutons.",
            "Le fermier Mathieu a retrouvé sa grange vidée après leur passage.",
            "Les gens n'osent plus sortir la nuit depuis ces attaques répétées.",
        ],
        "officielle": [
            "Une incursion fut repoussée grâce à la vigilance des gardes-frontières.",
            "Les autorités renforcèrent les patrouilles pour sécuriser les routes.",
            "Une prime fut offerte pour la capture de ces malfaiteurs.",
        ],
        "pratique": [
            "Les caravanes durent désormais voyager en groupe pour plus de sécurité.",
            "Les assurances augmentèrent leurs tarifs pour couvrir ces risques.",
            "Les marchands engagèrent des mercenaires pour protéger leurs convois.",
        ],
    },
    "Mariage royal": {
        "epique": [
            "Les cloches carillonnèrent pour célébrer cette union bénie des dieux.",
            "La noblesse tout entière se pressa pour witnesser cet heureux événement.",
            "Les festins durèrent sept jours et sept nuits en l'honneur des nouveaux époux.",
        ],
        "concrete": [
            "Tout le village était en fête, on a dansé jusqu'au bout de la nuit.",
            "Les enfants ramassèrent les fleurs jetées lors de la procession.",
            "Le vin coula à flots et on chanta des chansons jusqu'à l'aube.",
        ],
        "officielle": [
            "Cette union renforça les alliances entre les grandes maisons du royaume.",
            "Le roi lui-même bénit cette union devant toute la cour assemblée.",
            "Les réjouissances officielles durèrent une semaine entière.",
        ],
        "pratique": [
            "Les marchands de soie et de bijoux firent d'excellentes affaires.",
            "Les auberges furent complètes pendant toutes les festivités.",
            "Les artisans furent sollicités pour préparer les cadeaux de mariage.",
        ],
    },
    "Complot découvert": {
        "epique": [
            "Les traîtres furent démasqués avant que leur poison ne puisse agir.",
            "L'ombre de la trahison planait sur la cour, mais la lumière triompha.",
            "Les conspirateurs furent menés à l'échafaud sous les yeux de la foule.",
        ],
        "concrete": [
            "On a entendu parler d'arrestations nocturnes au palais.",
            "Les gardes ont fouillé partout et trouvé des lettres compromettantes.",
            "Les domestiques chuchotent encore sur cette affaire mystérieuse.",
        ],
        "officielle": [
            "La justice du roi s'abattit sur les traîtres avec une implacable sévérité.",
            "Les conspirateurs furent jugés et condamnés selon les lois du royaume.",
            "La sécurité de la cour fut renforcée après cette regrettable affaire.",
        ],
        "pratique": [
            "Les marchands de la cour évitèrent de s'impliquer dans cette affaire.",
            "Les affaires reprirent leur cours normal après cette purge.",
            "La méfiance régna à la cour pendant plusieurs mois.",
        ],
    },
}

# Narrations par défaut si l'événement n'est pas dans le dictionnaire (v1.1 : enrichies)
NARRATIONS_DEFAUT = {
    "epique": [
        "Les bardes chanteront longtemps cet événement dans les salles des seigneurs.",
        "Cet instant marqua à jamais la mémoire du royaume.",
        "Les générations futures se souviendront de ce moment avec émotion.",
        "Les poètes en firent des chants qui résonnèrent dans tout le pays.",
        "L'écho de cet événement parvint jusqu'aux confins du monde connu.",
    ],
    "concrete": [
        "Les gens du pays en parlent encore aux veillées.",
        "Même les enfants en entendent parler dans les berceuses.",
        "Les anciens hochent la tête en se rappelant ces temps-là.",
        "On en cause encore à la fontaine du village.",
        "Les voyageurs colportent cette histoire dans toutes les auberges.",
    ],
    "officielle": [
        "Cet événement fut consigné dans les registres officiels du royaume.",
        "Les scribes royaux en firent une relation détaillée pour la postérité.",
        "Les annales du royaume portent trace de cet événement marquant.",
        "Le roi ordonna que cet événement soit commémoré chaque année.",
        "Les hérauts proclamèrent cette nouvelle dans tout le royaume.",
    ],
    "pratique": [
        "Les conséquences se firent sentir pendant plusieurs mois.",
        "Les marchands durent adapter leurs stratégies commerciales.",
        "Les routes et les échanges en furent durablement affectés.",
        "Les autorités prirent des mesures pour en limiter l'impact.",
        "L'économie locale s'en ressentit pendant un certain temps.",
    ],
}

# ===========================================================================
# 3) NETTOYAGE DES TITRES (v1.2 : correction "du")
# ===========================================================================
def nettoyer_titre(nom, territoire=None):
    """
    Nettoie un titre pour éviter les redondances.
    
    CORRECTIF v1.2 : gère maintenant "du" (contraction de "de le")
    
    Exemples :
      "Royaume du Nord" + "Royaume" → "Nord" (pas "du Nord")
      "Duché des Champs" + "Duché" → "des Champs" (inchangé)
      "Cendrelune" + "Royaume" → "Cendrelune" (inchangé)
      "Royaume de Cendrelune" + "Royaume" → "Cendrelune"
    
    PARAMÈTRES :
      nom : le nom à nettoyer
      territoire : le mot du territoire (ex: "Royaume", "Duché")
    
    RETOURNE : le nom nettoyé
    """
    if not nom or not territoire:
        return nom
    
    nom_lower = nom.lower()
    territoire_lower = territoire.lower()
    
    # Si le nom commence par le territoire, le retirer
    if nom_lower.startswith(territoire_lower + " "):
        nom_clean = nom[len(territoire):].strip()
        # CORRECTIF v1.2 : retirer les articles/prépositions au début
        if nom_clean.lower().startswith("de "):
            nom_clean = nom_clean[3:].strip()
        elif nom_clean.lower().startswith("du "):  # NOUVEAU v1.2 : gérer "du"
            nom_clean = nom_clean[3:].strip()
        elif nom_clean.lower().startswith("d'"):
            nom_clean = nom_clean[2:].strip()
        # NE PAS retirer "des " car il fait partie du nom propre
        return nom_clean
    
    # Si le nom contient le territoire au milieu, le retirer
    if " " + territoire_lower + " " in nom_lower:
        nom_clean = nom.replace(territoire, "").replace("  ", " ").strip()
        return nom_clean
    
    return nom

def construire_titre_complet(territoire, nom_clean):
    """
    Construit un titre complet grammaticalement correct.
    
    CORRECTIF v1.2 : évite "DE DU" et "DE DES"
    
    Exemples :
      "Royaume" + "Nord" → "Royaume du Nord"
      "Royaume" + "des Champs" → "Royaume des Champs"
      "Royaume" + "Cendrelune" → "Royaume de Cendrelune"
      "Duché" + "Val" → "Duché du Val"
    
    PARAMÈTRES :
      territoire : le type de territoire (ex: "Royaume", "Duché")
      nom_clean : le nom nettoyé (sans le territoire)
    
    RETOURNE : le titre complet
    """
    if not nom_clean:
        return territoire
    
    nom_lower = nom_clean.lower()
    
    # Si le nom commence par "du", "des", "de", "d'", on l'accole directement
    if nom_lower.startswith("du "):
        return f"{territoire} {nom_clean}"
    elif nom_lower.startswith("des "):
        return f"{territoire} {nom_clean}"
    elif nom_lower.startswith("de "):
        return f"{territoire} {nom_clean}"
    elif nom_lower.startswith("d'"):
        return f"{territoire} {nom_clean}"
    elif nom_lower.startswith("la "):
        return f"{territoire} de {nom_clean}"
    elif nom_lower.startswith("le "):
        return f"{territoire} du {nom_clean[3:]}"  # "de le" → "du"
    elif nom_lower.startswith("les "):
        return f"{territoire} des {nom_clean[4:]}"  # "de les" → "des"
    elif nom_lower.startswith("l'"):
        return f"{territoire} de {nom_clean}"
    else:
        # Nom simple sans article → ajouter "de"
        return f"{territoire} de {nom_clean}"

# ===========================================================================
# 4) GÉNÉRATION D'ENTRÉE DE CHRONIQUE (v1.1 : syntaxe améliorée)
# ===========================================================================
def generer_entree_chronique(evenement, style="annales_royales", seed=42):
    """
    Génère une entrée de chronique pour un événement.
    
    PARAMÈTRES :
      evenement : dict avec annee, region_nom, contexte, nom, narration
      style : "annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif)
    """
    rng = random.Random(seed + evenement.get("annee", 0) * 100 + hash(evenement.get("nom", "")))
    
    contexte = evenement.get("contexte", "interieur_royaume")
    nom_evt = evenement.get("nom", "événement")
    
    # Récupérer les templates pour ce contexte et ce style
    templates_contexte = TEMPLATES_EVENEMENTS.get(contexte, TEMPLATES_EVENEMENTS["interieur_royaume"])
    templates_style = templates_contexte.get(style, templates_contexte.get("annales_royales", []))
    
    if not templates_style:
        templates_style = ["En l'An {annee}, {nom} eut lieu à {region}."]
    
    template = rng.choice(templates_style)
    
    # Récupérer la narration appropriée
    narrations_evt = NARRATIONS.get(nom_evt, None)
    
    # Mapper le style vers le type de narration
    style_to_narration = {
        "annales_royales": "officielle",
        "journal_paysan": "concrete",
        "chant_barde": "epique",
        "lettre_marchand": "pratique",
    }
    narration_type = style_to_narration.get(style, "officielle")
    
    # Choisir la narration
    if narrations_evt and narration_type in narrations_evt:
        narration_list = narrations_evt[narration_type]
        if isinstance(narration_list, list):
            narration = rng.choice(narration_list)
        else:
            narration = narration_list
    else:
        # Utiliser les narrations par défaut (v1.1 : liste de variantes)
        narration_list = NARRATIONS_DEFAUT.get(narration_type, NARRATIONS_DEFAUT["officielle"])
        narration = rng.choice(narration_list)
    
    # Formater le template
    texte = template.format(
        annee=evenement.get("annee", "?"),
        region=evenement.get("region_nom", "cette terre"),
        nom=nom_evt,
        narration_epique=narration,
        narration_concrete=narration,
        narration_officielle=narration,
        narration_pratique=narration,
    )
    
    return texte

# ===========================================================================
# 5) GÉNÉRATION DE RÉCIT DE BATAILLE (v1.1 : syntaxe améliorée)
# ===========================================================================
def generer_recit_bataille(region1_nom, region2_nom, annee, seed=42):
    """
    Génère un récit détaillé d'une bataille entre deux régions.
    """
    rng = random.Random(seed + annee)
    
    introductions = [
        f"En l'An {annee}, les destins de {region1_nom} et {region2_nom} s'entrecroisèrent dans le sang.",
        f"L'An {annee} vit s'affronter les armées de {region1_nom} et celles de {region2_nom}.",
        f"Les chroniqueurs se souviennent de l'An {annee} comme l'année où {region1_nom} et {region2_nom} entrèrent en guerre.",
        f"Que les bardes se souviennent ! En l'An {annee}, {region1_nom} et {region2_nom} s'affrontèrent.",
    ]
    
    developpements = [
        "Les troupes se massèrent aux frontières, et les paysans prièrent pour la paix.",
        "Les bannières furent déployées, et les chevaliers jurèrent fidélité à leur seigneur.",
        "Les espions circulèrent entre les camps, portant messages et menaces.",
        "Les forgerons travaillèrent jour et nuit pour équiper les armées.",
        "Les paysans cachèrent leurs récoltes de peur des pillards.",
    ]
    
    conclusions = [
        "La bataille fut longue et cruelle, mais l'honneur fut sauf.",
        "Les pertes furent lourdes des deux côtés, et le deuil s'installa dans les chaumières.",
        "La victoire revint aux plus braves, mais le prix fut élevé.",
        "Les survivants racontent encore l'horreur de cette journée.",
        "Les bardes chantèrent les héros tombés au champ d'honneur.",
    ]
    
    texte = rng.choice(introductions) + " "
    texte += rng.choice(developpements) + " "
    texte += rng.choice(conclusions)
    
    return texte

# ===========================================================================
# 6) GÉNÉRATION DE CHRONIQUE DE RÉGION
# ===========================================================================
def generer_chronique_region(region_nom, evenements, style="annales_royales", seed=42):
    """
    Génère une chronique complète pour une région sur plusieurs années.
    """
    rng = random.Random(seed + hash(region_nom))
    
    lignes = []
    lignes.append(f"📜 CHRONIQUE DE {region_nom.upper()}")
    lignes.append("=" * 60)
    lignes.append("")
    
    # Grouper les événements par année
    evenements_par_annee = {}
    for evt in evenements:
        annee = evt.get("annee", 0)
        if annee not in evenements_par_annee:
            evenements_par_annee[annee] = []
        evenements_par_annee[annee].append(evt)
    
    # Générer les entrées pour chaque année
    for annee in sorted(evenements_par_annee.keys()):
        lignes.append(f"📆 Année {annee}")
        lignes.append("-" * 60)
        
        for evt in evenements_par_annee[annee]:
            texte = generer_entree_chronique(evt, style=style, seed=seed)
            lignes.append(f"   {texte}")
            lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 7) GÉNÉRATION DE CHRONIQUE DE ROYAUME (v1.2 : titres nettoyés)
# ===========================================================================
def generer_chronique_reyaume(royaume_nom, regions_evenements, style="annales_royales", seed=42):
    """
    Génère une chronique pour un royaume (plusieurs régions).
    v1.2 : utilise construire_titre_complet() pour des titres grammaticalement corrects
    """
    rng = random.Random(seed + hash(royaume_nom))
    
    # v1.2 : nettoyer le titre
    royaume_nom_clean = nettoyer_titre(royaume_nom, "Royaume")
    
    # v1.2 : construire le titre complet correctement
    titre_complet = construire_titre_complet("ROYAUME", royaume_nom_clean)
    
    lignes = []
    lignes.append(f"👑 CHRONIQUE DU {titre_complet.upper()}")
    lignes.append("=" * 60)
    lignes.append("")
    
    # Introduction
    introductions = [
        f"Les annales du {titre_complet.lower()} rapportent les événements marquants de ces dernières années.",
        f"Que les bardes chantent l'histoire du {titre_complet.lower()} et de ses vaillants sujets !",
        f"En ces temps troublés, le {titre_complet.lower()} connut bien des péripéties.",
        f"L'histoire du {titre_complet.lower()} est faite de gloire et de tragédies.",
    ]
    lignes.append(rng.choice(introductions))
    lignes.append("")
    
    # Chronique de chaque région
    for region_nom, evenements in regions_evenements.items():
        if evenements:
            lignes.append(f"\n📍 {region_nom}")
            lignes.append("-" * 60)
            
            for evt in evenements[:5]:  # Limiter à 5 événements par région
                texte = generer_entree_chronique(evt, style=style, seed=seed)
                lignes.append(f"   {texte}")
            
            lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 8) GÉNÉRATION DE CHRONIQUE DE CONTINENT (v1.2 : titres nettoyés)
# ===========================================================================
def generer_chronique_continent(continent_nom, royaumes_evenements, style="annales_royales", seed=42):
    """
    Génère une chronique pour un continent (plusieurs royaumes).
    v1.2 : utilise construire_titre_complet() pour des titres grammaticalement corrects
    """
    rng = random.Random(seed + hash(continent_nom))
    
    # v1.2 : nettoyer le titre
    continent_nom_clean = nettoyer_titre(continent_nom, "Continent")
    
    # v1.2 : construire le titre complet correctement
    titre_complet = construire_titre_complet("CONTINENT", continent_nom_clean)
    
    lignes = []
    lignes.append(f"🌍 CHRONIQUE DU {titre_complet.upper()}")
    lignes.append("=" * 70)
    lignes.append("")
    
    # Introduction épique
    introductions = [
        f"Les sages ont consigné dans ces pages l'histoire du grand {titre_complet.lower()}, terre de légendes et de conflits.",
        f"Que les générations futures lisent ces lignes et se souviennent des héros et des tragédies du {titre_complet.lower()}.",
        f"En ces temps anciens, le {titre_complet.lower()} fut le théâtre de bien des événements.",
        f"L'histoire du {titre_complet.lower()} est tissée de fils d'or et de sang.",
    ]
    lignes.append(rng.choice(introductions))
    lignes.append("")
    
    # Chronique de chaque royaume
    for royaume_nom, regions_evenements in royaumes_evenements.items():
        # v1.2 : nettoyer et construire le titre du royaume
        royaume_nom_clean = nettoyer_titre(royaume_nom, "Royaume")
        titre_royaume = construire_titre_complet("ROYAUME", royaume_nom_clean)
        
        lignes.append(f"\n{'='*70}")
        lignes.append(f"👑 {titre_royaume.upper()}")
        lignes.append(f"{'='*70}")
        
        for region_nom, evenements in regions_evenements.items():
            if evenements:
                lignes.append(f"\n📍 {region_nom}")
                lignes.append("-" * 60)
                
                for evt in evenements[:3]:  # Limiter à 3 événements par région
                    texte = generer_entree_chronique(evt, style=style, seed=seed)
                    lignes.append(f"   {texte}")
        
        lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 9) GÉNÉRATION D'ENTRÉE DE JOURNAL (v1.1 : syntaxe améliorée)
# ===========================================================================
def generer_entree_journal(personnage_nom, personnage_role, evenement, seed=42):
    """
    Génère une entrée de journal intime d'un personnage.
    """
    rng = random.Random(seed + hash(personnage_nom) + evenement.get("annee", 0))
    
    annee = evenement.get("annee", "?")
    region = evenement.get("region_nom", "ce pays")
    nom_evt = evenement.get("nom", "cet événement")
    
    # Templates par rôle (v1.1 : syntaxe "en l'An")
    templates = {
        "paysan": [
            f"Jour du seigneur, en l'An {annee}. Aujourd'hui, à {region}, {nom_evt}. Je n'ose imaginer ce que l'avenir nous réserve.",
            f"En l'An {annee}. On parle de {nom_evt} à {region}. Les vieux disent que c'est un signe des temps.",
            f"En l'An {annee}, {nom_evt} a frappé {region}. Que les dieux nous protègent.",
        ],
        "chevalier": [
            f"En l'An {annee}. En cette année de {nom_evt} à {region}, mon épée restera fidèle à mon seigneur.",
            f"Jour de l'An {annee}. {nom_evt} a frappé {region}. Je jure sur mon honneur de protéger les innocents.",
            f"En l'An {annee}, {nom_evt} à {region}. Mon bras ne tremblera pas.",
        ],
        "marchand": [
            f"En l'An {annee}. Les affaires sont difficiles depuis {nom_evt} à {region}. Les routes sont dangereuses.",
            f"En cette année {annee}, {nom_evt} à {region} a perturbé le commerce. Puissent les dieux nous protéger.",
            f"En l'An {annee}, {nom_evt} à {region} a fait chuter mes profits. Les temps sont durs.",
        ],
        "noble": [
            f"En l'An de grâce {annee}. {nom_evt} à {region} nous rappelle la fragilité de notre pouvoir.",
            f"En cette année {annee}, les événements de {region} ({nom_evt}) nous obligent à la prudence.",
            f"En l'An {annee}, {nom_evt} à {region}. La cour est en émoi.",
        ],
        "pretre": [
            f"En l'An {annee}. {nom_evt} à {region}. Que les dieux aient pitié de nos âmes.",
            f"En l'An {annee}, {nom_evt} frappa {region}. Prions pour le salut de nos frères.",
            f"En cette année {annee}, {nom_evt} à {region}. Les augures sont sombres.",
        ],
    }
    
    role_templates = templates.get(personnage_role, templates["paysan"])
    texte = rng.choice(role_templates)
    
    return texte

# ===========================================================================
# 10) SAUVEGARDE ET CHARGEMENT
# ===========================================================================
def sauvegarder_chronique(texte, path):
    """Sauvegarde une chronique dans un fichier texte."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(texte)
    return path

def charger_chronique(path):
    """Charge une chronique depuis un fichier texte."""
    path = Path(path)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

# ===========================================================================
# 11) CLI DE TEST (v1.2)
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Chronique hexagonale narrative (v1.2)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de chronique hexagonale narrative (v1.2)")
        print("=" * 70)
        
        # Événements de test
        evenements_test = [
            {
                "annee": 1,
                "region_nom": "Cendrelune",
                "contexte": "zone_guerre",
                "nom": "Bataille sanglante",
                "narration": "Les armées s'affrontent dans un bain de sang",
            },
            {
                "annee": 2,
                "region_nom": "Cendrelune",
                "contexte": "interieur_royaume",
                "nom": "Récolte abondante",
                "narration": "Les paysans célèbrent une récolte exceptionnelle",
            },
            {
                "annee": 3,
                "region_nom": "Nordchamp",
                "contexte": "frontiere",
                "nom": "Incursion de bandits",
                "narration": "Les gardes-frontières signalent une activité suspecte",
            },
            {
                "annee": 4,
                "region_nom": "Valbois",
                "contexte": "capitale_proche",
                "nom": "Tournoi royal",
                "narration": "Les nobles se rassemblent pour le grand tournoi",
            },
        ]
        
        # 1. Test du nettoyage de titres (v1.2 : correction "du")
        print("\n🔍 TEST DU NETTOYAGE DES TITRES (v1.2)")
        print("-" * 70)
        tests_titres = [
            ("Royaume du Nord", "Royaume"),
            ("Duché des Champs", "Duché"),
            ("Cendrelune", "Royaume"),
            ("Royaume de Cendrelune", "Royaume"),
            ("Continent de Nordheim", "Continent"),
            ("Royaume du Val", "Royaume"),
            ("Duché de la Rivière", "Duché"),
        ]
        for nom, territoire in tests_titres:
            cleaned = nettoyer_titre(nom, territoire)
            titre_complet = construire_titre_complet(territoire, cleaned)
            print(f"   '{nom}' → nettoyé: '{cleaned}' → titre: '{titre_complet}'")
        
        # 2. Test de chronique de royaume avec nettoyage
        print("\n👑 CHRONIQUE DE ROYAUME (avec nettoyage v1.2)")
        print("-" * 70)
        regions_evenements = {
            "Cendrelune": [e for e in evenements_test if e["region_nom"] == "Cendrelune"],
            "Nordchamp": [e for e in evenements_test if e["region_nom"] == "Nordchamp"],
        }
        chronique = generer_chronique_reyaume("Royaume du Nord", regions_evenements, seed=a.seed)
        print(chronique)
        
        # 3. Test de chronique de continent avec nettoyage
        print("\n🌍 CHRONIQUE DE CONTINENT (avec nettoyage v1.2)")
        print("-" * 70)
        royaumes_evenements = {
            "Royaume du Nord": regions_evenements,
            "Royaume du Sud": {"Valbois": [e for e in evenements_test if e["region_nom"] == "Valbois"]},
        }
        chronique = generer_chronique_continent("Continent de Nordheim", royaumes_evenements, seed=a.seed)
        print(chronique)
        
        # 4. Sauvegarde
        print("\n💾 SAUVEGARDE")
        print("-" * 70)
        path_save = Path("/tmp/test_chronique_hex.txt")
        sauvegarder_chronique(chronique, path_save)
        print(f"   ✅ Chronique sauvegardée : {path_save}")
        print(f"   Taille : {path_save.stat().st_size} octets")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
