"""
Module de Détection de Faux Billets — Service Intégré
Extrait et adapté du projet API-REST-Detection-Faux-Billets-G10.
Contient le pipeline d'analyse complet : OCR, Visuel, FFT, CNN.
"""

import cv2
import numpy as np
import os
import re
import uuid
import hashlib
from datetime import datetime, timezone

# ── CNN / Deep Learning ──
try:
    import tensorflow as tf
    from tensorflow import keras
    from tensorflow.keras import layers
    TENSORFLOW_DISPONIBLE = True
except ImportError:
    TENSORFLOW_DISPONIBLE = False
    print("[ATTENTION] TensorFlow n'est pas installé. Le module CNN sera désactivé.")

# ── OCR ──
try:
    import easyocr
    reader_latin = easyocr.Reader(['fr', 'en'], gpu=False)
    reader_arabic = easyocr.Reader(['ar', 'en'], gpu=False)
    EASYOCR_DISPONIBLE = True
except ImportError:
    EASYOCR_DISPONIBLE = False
    reader_latin = None
    reader_arabic = None
    print("[ATTENTION] EasyOCR n'est pas installé. Le module OCR sera désactivé.")


# ═══════════════════════════════════════════════════════════════
# CONFIGURATION DES ÉMETTEURS & FORMATS
# ═══════════════════════════════════════════════════════════════

EMETTEURS_CONNUS = {
    "BEAC": {
        "noms": ["BANQUE DES ETATS DE L AFRIQUE CENTRALE",
                 "BANQUE DES ÉTATS DE L'AFRIQUE CENTRALE", "BEAC", "B.E.A.C"],
        "devises": ["FRANC", "FRANCS", "FCFA", "CFA"],
        "valeurs_valides": [500, 1000, 2000, 5000, 10000],
    },
    "BCEAO": {
        "noms": ["BANQUE CENTRALE DES ETATS DE L AFRIQUE DE L OUEST",
                 "BANQUE CENTRALE DES ÉTATS DE L'AFRIQUE DE L'OUEST",
                 "BCEAO", "B.C.E.A.O", "BCEO", "BCE AO"],
        "devises": ["FRANC", "FRANCS", "FCFA", "CFA", "DIX MILLE", "MILLE"],
        "valeurs_valides": [500, 1000, 2000, 5000, 10000],
    },
    "BANK OF CANADA": {
        "noms": ["BANK OF CANADA", "BANQUE DU CANADA"],
        "devises": ["DOLLAR", "DOLLARS"],
        "valeurs_valides": [5, 10, 20, 50, 100],
    },
}

MOTS_SUSPECTS = ["COPY", "SPECIMEN", "VOID", "FAKE", "PROP", "FAUX", "BILLET",
                 "MOTION PICTURE", "CADAUA", "REPLICA", "REPRODUCTION",
                 "AFFAIRES", "CAMSCANNER", "SCANNER", "SAMPLE"]

FORMATS_SERIE = {
    "BEAC":           r"^\d{7,9}[A-Z]\d$",
    "BCEAO":          r"^\d{9,12}[A-Z]$",
    "BANK OF CANADA": r"^[A-Z]{2,3}\d{6,8}$",
}

POIDS_MODULES = {
    "texte":       0.30,
    "visuel":      0.25,
    "frequentiel": 0.15,
    "cnn":         0.30,
}


# ═══════════════════════════════════════════════════════════════
# CNN — Réseau de Neurones Convolutif
# ═══════════════════════════════════════════════════════════════

def construire_modele_cnn(input_shape=(128, 256, 3)):
    """CNN pour classification binaire : AUTHENTIQUE vs FAUX."""
    if not TENSORFLOW_DISPONIBLE:
        return None

    modele = keras.Sequential([
        layers.Conv2D(32, (3, 3), activation='relu', padding='same',
                      input_shape=input_shape, name='conv1_features_bas'),
        layers.BatchNormalization(),
        layers.MaxPooling2D((2, 2)),
        layers.Dropout(0.1),

        layers.Conv2D(64, (3, 3), activation='relu', padding='same',
                      name='conv2_trame'),
        layers.BatchNormalization(),
        layers.MaxPooling2D((2, 2)),
        layers.Dropout(0.2),

        layers.Conv2D(128, (3, 3), activation='relu', padding='same',
                      name='conv3_structure'),
        layers.BatchNormalization(),
        layers.MaxPooling2D((2, 2)),
        layers.Dropout(0.25),

        layers.Conv2D(256, (3, 3), activation='relu', padding='same',
                      name='conv4_semantique'),
        layers.GlobalAveragePooling2D(),

        layers.Dense(512, activation='relu', name='dense_classificateur'),
        layers.Dropout(0.5),
        layers.Dense(128, activation='relu'),
        layers.Dense(1, activation='sigmoid', name='sortie_authenticite'),
    ], name='CNN_Faux_Billets')

    modele.compile(
        optimizer=keras.optimizers.Adam(learning_rate=0.0001),
        loss='binary_crossentropy',
        metrics=['accuracy', keras.metrics.AUC(name='auc')]
    )
    return modele


CHEMIN_MODELE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modele_cnn_billets.h5")


def charger_ou_initialiser_cnn():
    """Charge le modèle s'il existe, sinon initialise un nouveau modèle."""
    if not TENSORFLOW_DISPONIBLE:
        return None, False

    modele = construire_modele_cnn()
    entraine = False
    if os.path.exists(CHEMIN_MODELE):
        try:
            modele.load_weights(CHEMIN_MODELE)
            entraine = True
            print(f"[OK] Modèle CNN chargé depuis {CHEMIN_MODELE}")
        except Exception as e:
            print(f"[ATTENTION] Impossible de charger les poids CNN : {e}")
    else:
        print("[INFO] Aucun modèle CNN sauvegardé — modèle vierge utilisé")
    return modele, entraine


# Initialisation globale du CNN
modele_cnn, CNN_ENTRAINE = charger_ou_initialiser_cnn()


def preparer_image_cnn(img, taille=(256, 128)):
    """Prétraitement standard pour le CNN."""
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    img_resized = cv2.resize(img_rgb, taille)
    img_norm = img_resized.astype(np.float32) / 255.0
    return np.expand_dims(img_norm, axis=0)


def analyser_avec_cnn(img):
    """Analyse via le réseau de neurones convolutif."""
    try:
        if not TENSORFLOW_DISPONIBLE or modele_cnn is None:
            return {"disponible": False, "score": 50, "verdict_cnn": "NON_DISPONIBLE",
                    "raison": "TensorFlow non installé", "anomalies": []}

        entree = preparer_image_cnn(img)
        probabilite = float(modele_cnn.predict(entree, verbose=0)[0][0])
        score = int(probabilite * 100)

        if CNN_ENTRAINE:
            if probabilite >= 0.70:
                verdict = "AUTHENTIQUE"
            elif probabilite >= 0.40:
                verdict = "SUSPECT"
            else:
                verdict = "FAUX"
            disponible = True
        else:
            verdict = "NON_DISPONIBLE"
            score = 50
            disponible = False

        return {
            "disponible": disponible, "score": score,
            "probabilite_authenticite": round(probabilite, 4),
            "verdict_cnn": verdict, "modele_entraine": CNN_ENTRAINE,
            "anomalies": [] if verdict != "FAUX" else ["CNN : profil visuel incompatible"],
        }
    except Exception as e:
        return {"disponible": False, "score": 50, "verdict_cnn": "ERREUR",
                "erreur": str(e), "anomalies": []}


# ═══════════════════════════════════════════════════════════════
# MODULE USURE
# ═══════════════════════════════════════════════════════════════

def _variance_locale(gris, bloc=16):
    variances = []
    h, w = gris.shape
    for y in range(0, h - bloc, bloc):
        for x in range(0, w - bloc, bloc):
            variances.append(float(np.var(gris[y:y+bloc, x:x+bloc])))
    return float(np.mean(variances)) if variances else 0.0


def _detecter_taches_locales(gris, bloc=32):
    h, w = gris.shape
    anomalies_count = 0
    total_blocs = 0
    for y in range(0, h - bloc, bloc):
        for x in range(0, w - bloc, bloc):
            patch = gris[y:y+bloc, x:x+bloc]
            y1, y2 = max(0, y-bloc), min(h, y+2*bloc)
            x1, x2 = max(0, x-bloc), min(w, x+2*bloc)
            voisinage = gris[y1:y2, x1:x2]
            if float(np.mean(voisinage)) > 30 and (float(np.mean(voisinage)) - float(np.mean(patch))) > 40:
                anomalies_count += 1
            total_blocs += 1
    return min(1.0, anomalies_count / max(total_blocs * 0.15, 1))


def evaluer_usure(img):
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    saturation = float(np.mean(hsv[:, :, 1]))
    score_delavage = max(0.0, 1.0 - saturation / 70.0)
    variance_locale = _variance_locale(gris, bloc=8)
    variance_globale = float(np.var(gris))
    ratio_coherence = variance_locale / max(variance_globale / 10.0, 1.0)
    score_froissement = min(1.0, max(0.0, (ratio_coherence - 1.0) / 4.0))
    score_taches = _detecter_taches_locales(gris)
    laplacian_var = float(cv2.Laplacian(gris, cv2.CV_64F).var())
    est_flou = laplacian_var < 100
    usure_brute = float(np.mean([score_delavage, score_froissement, score_taches]))
    usure_finale = usure_brute * (0.7 if (not est_flou and saturation > 50) else 1.0)
    usure_finale = round(min(1.0, usure_finale), 3)
    niveau = ("NEUF" if usure_finale < 0.2 else
              "USAGÉ" if usure_finale < 0.45 else
              "TRÈS USAGÉ" if usure_finale < 0.70 else "DÉLABRÉ")
    return {
        "coefficient": usure_finale, "niveau": niveau,
        "details": {"delavage": round(score_delavage, 3),
                     "froissement": round(score_froissement, 3),
                     "taches": round(score_taches, 3),
                     "nettete_image": round(min(laplacian_var / 500, 1.0), 3)}
    }


# ═══════════════════════════════════════════════════════════════
# MODULE OCR / TEXTE
# ═══════════════════════════════════════════════════════════════

def analyser_texte(chemin_image):
    if not EASYOCR_DISPONIBLE:
        return {"score": 50, "anomalies": ["Module OCR non disponible"],
                "texte_brut": "", "emetteur": "Inconnu", "devise": "Inconnue",
                "numero_serie": "Non détecté", "valeur": None, "confiance_ocr": 0.0}

    resultats_latin = reader_latin.readtext(chemin_image, detail=1)
    resultats_arabic = reader_arabic.readtext(chemin_image, detail=1)
    resultats_ocr = resultats_latin + resultats_arabic

    score = 50
    anomalies = []
    emetteur_detecte = "Inconnu"
    devise_detectee = "Inconnue"
    numero_serie = "Non détecté"
    valeur_numerique = None

    if not resultats_ocr:
        return {"score": score, "anomalies": ["Texte non lisible"],
                "texte_brut": "", "emetteur": emetteur_detecte, "devise": devise_detectee,
                "numero_serie": numero_serie, "valeur": valeur_numerique, "confiance_ocr": 0.0}

    textes = [r[1] for r in resultats_ocr]
    confiances = [r[2] for r in resultats_ocr]
    texte_brut = " ".join(textes).upper()
    texte_n = re.sub(r'(?<=[A-Z])\.(?=[A-Z])', '', texte_brut)
    texte_n = re.sub(r'\b([A-Z])\s([A-Z])\s([A-Z])\s([A-Z])\s([A-Z])\b', r'\1\2\3\4\5', texte_n)
    texte_n = re.sub(r'\b([A-Z])\s([A-Z])\s([A-Z])\s([A-Z])\b', r'\1\2\3\4', texte_n)
    texte_n = re.sub(r'(\d{7,12})\s+([A-Z])\b', r'\1\2', texte_n)
    confiance_moy = float(np.mean(confiances))

    for mot in MOTS_SUSPECTS:
        if mot in texte_n:
            anomalies.append(f"MOT INTERDIT : '{mot}' — preuve de contrefaçon")
            score -= 50

    for nom_emetteur, infos in EMETTEURS_CONNUS.items():
        for nom in infos["noms"]:
            if nom in texte_n:
                emetteur_detecte = nom_emetteur
                score += 15
                break

    for emetteur, infos in EMETTEURS_CONNUS.items():
        for devise in infos["devises"]:
            if devise in texte_n:
                devise_detectee = devise
                score += 8
                break

    tokens = re.split(r'\s+', texte_n)
    for token in tokens:
        token_clean = re.sub(r'[^A-Z0-9]', '', token)
        for zone, pattern in FORMATS_SERIE.items():
            if re.fullmatch(pattern, token_clean):
                numero_serie = token_clean
                score += 20
                break
        if numero_serie != "Non détecté":
            break

    if numero_serie == "Non détecté":
        candidats = re.findall(r'\d{7,12}[A-Z]', texte_n)
        if candidats:
            numero_serie = candidats[0]
            score += 15

    nombres = re.findall(r'\b(500|1000|2000|5000|10000|20|50|100)\b', texte_n)
    if nombres:
        valeur_numerique = int(nombres[0])
        if emetteur_detecte in EMETTEURS_CONNUS:
            if valeur_numerique in EMETTEURS_CONNUS[emetteur_detecte]["valeurs_valides"]:
                score += 10
            else:
                anomalies.append(f"Valeur {valeur_numerique} inhabituelle pour {emetteur_detecte}")
                score -= 15

    return {
        "score": max(0, min(score, 100)), "anomalies": anomalies,
        "texte_brut": texte_n[:600], "emetteur": emetteur_detecte,
        "devise": devise_detectee, "numero_serie": numero_serie,
        "valeur": valeur_numerique, "confiance_ocr": round(confiance_moy, 3),
    }


# ═══════════════════════════════════════════════════════════════
# MODULE VISUEL
# ═══════════════════════════════════════════════════════════════

def analyser_visuel(img, usure):
    anomalies = []
    score = 50
    coeff_usure = usure["coefficient"]
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gris.shape

    relief = float(np.std(gris))
    seuil_min = max(20, 40 - coeff_usure * 25)
    if relief >= seuil_min:
        score += 15
    elif relief >= seuil_min * 0.6:
        score += 5
    else:
        anomalies.append(f"Relief très faible ({relief:.1f})")
        score -= 10

    bords = cv2.Canny(gris, 60, 180)
    densite = float(np.sum(bords > 0)) / bords.size
    seuil_trame = max(0.02, 0.06 - coeff_usure * 0.04)
    if densite >= seuil_trame:
        score += 15
    elif densite >= seuil_trame * 0.5:
        score += 5
    else:
        anomalies.append(f"Trame très insuffisante ({densite:.4f})")
        score -= 10

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    sat = float(np.mean(hsv[:, :, 1]))
    if coeff_usure > 0.4 and sat < 50:
        score += 5
    elif 35 < sat < 170:
        score += 12
    elif sat > 200:
        anomalies.append(f"Saturation artificielle ({sat:.0f})")
        score -= 15
    else:
        score += 5

    _, zones_lum = cv2.threshold(gris, 215, 255, cv2.THRESH_BINARY)
    ratio_lum = float(np.sum(zones_lum > 0)) / zones_lum.size
    if 0.01 < ratio_lum < 0.30:
        score += 8

    ratio = max(w, h) / min(w, h) if min(w, h) > 0 else 1
    if 1.7 < ratio < 3.2:
        score += 5

    var_loc = _variance_locale(gris)
    if var_loc > 150:
        score += 5
    elif var_loc < 80 and coeff_usure < 0.2:
        anomalies.append(f"Uniformité suspecte pour billet neuf ({var_loc:.0f})")
        score -= 8

    # ── Heuristique d'urgence (Spécifique aux faux billets marqués) ──
    # Détection de zones avec des couleurs rouge/magenta vives (feutre)
    lower_red1 = np.array([0, 100, 100])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([160, 100, 100])
    upper_red2 = np.array([180, 255, 255])
    
    mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
    mask_red = mask1 + mask2
    ratio_rouge = float(np.sum(mask_red > 0)) / mask_red.size
    
    if ratio_rouge > 0.015:  # Plus de 1.5% de pixels rouge vif (très rare sur un vrai billet)
        anomalies.append("Trace de feutre rouge/rose détectée (inscription suspecte)")
        score -= 50

    return {
        "score": max(0, min(score, 100)), "anomalies": anomalies,
        "mesures": {"relief": round(relief, 2), "densite_trame": round(densite, 4),
                     "saturation_moy": round(sat, 2), "ratio_dimensions": round(ratio, 3),
                     "variance_locale": round(var_loc, 2), "ratio_rouge": round(ratio_rouge, 4)}
    }


# ═══════════════════════════════════════════════════════════════
# MODULE FFT
# ═══════════════════════════════════════════════════════════════

def analyser_frequentiel(gris, usure):
    anomalies = []
    score = 50
    coeff_usure = usure["coefficient"]

    fft = np.fft.fft2(gris)
    fft_shift = np.fft.fftshift(fft)
    magnitude = np.log1p(np.abs(fft_shift))
    moy = float(np.mean(magnitude))
    max_val = float(np.max(magnitude))
    ratio_pic = max_val / moy if moy > 0 else 0
    seuil_pic = max(2.5, 5.0 - coeff_usure * 3.0)

    if ratio_pic > seuil_pic:
        score += 25
    elif ratio_pic > seuil_pic * 0.6:
        score += 10
        anomalies.append(f"Trame partielle (ratio={ratio_pic:.2f})")
    else:
        if coeff_usure < 0.3:
            anomalies.append("Spectre FFT faible — trame non détectée")
            score -= 15
        else:
            score -= 5

    h, w = magnitude.shape
    marge = min(h, w) // 6
    hautes_freq = magnitude.copy()
    hautes_freq[h//2-marge:h//2+marge, w//2-marge:w//2+marge] = 0
    energie_hf = float(np.mean(hautes_freq))
    if energie_hf > 4:
        score += 15
    elif energie_hf > 2:
        score += 8
    elif coeff_usure < 0.4:
        score -= 5
        anomalies.append(f"Peu de micro-détails ({energie_hf:.2f})")

    return {
        "score": max(0, min(score, 100)), "anomalies": anomalies,
        "mesures": {"ratio_pic_fft": round(ratio_pic, 3),
                     "energie_hautes_freq": round(energie_hf, 3)},
    }


# ═══════════════════════════════════════════════════════════════
# MOTEUR DE DÉCISION
# ═══════════════════════════════════════════════════════════════

def prendre_decision(scores, anomalies):
    anomalies_critiques = [a for a in anomalies
                           if any(k in a.upper() for k in
                                  ["INTERDIT", "FAKE", "COPY", "CADAUA", "FAUX", "BILLET", "AFFAIRES"])]

    if anomalies_critiques:
        return "FAUX_BILLET", "ÉLEVÉE", f"CONTREFAÇON CONFIRMÉE : {anomalies_critiques[0]}"

    score_pondere = 0
    poids_total = 0
    for module, poids in POIDS_MODULES.items():
        if module in scores and scores[module] is not None:
            score_pondere += scores[module] * poids
            poids_total += poids

    score_final = int(score_pondere / poids_total) if poids_total > 0 else 0
    score_final = max(0, min(score_final, 100))

    if score_final >= 65:
        return ("AUTHENTIQUE", "ÉLEVÉE" if score_final >= 80 else "MOYENNE",
                "Billet probablement authentique.")
    elif score_final >= 45:
        return ("SUSPECT", "FAIBLE",
                "Soumettre à expertise physique.")
    else:
        return ("FAUX_BILLET", "ÉLEVÉE",
                "Confisquer et transmettre au laboratoire.")


# ═══════════════════════════════════════════════════════════════
# PIPELINE PRINCIPAL — Fonction appelée par le contrôleur Flask
# ═══════════════════════════════════════════════════════════════

def analyser_billet(chemin_image):
    """
    Point d'entrée principal du service de détection.
    Requête utilisateur -> Contrôleur Flask -> Ce service -> Réponse.
    """
    img = cv2.imread(chemin_image)
    if img is None:
        return {"erreur": "Image illisible ou format non supporté"}

    analyse_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    usure = evaluer_usure(img)
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    res_texte = analyser_texte(chemin_image)
    res_visuel = analyser_visuel(img, usure)
    res_freq = analyser_frequentiel(gris, usure)
    res_cnn = analyser_avec_cnn(img)

    scores = {
        "texte": res_texte["score"],
        "visuel": res_visuel["score"],
        "frequentiel": res_freq["score"],
        "cnn": res_cnn["score"] if res_cnn.get("disponible") else None,
    }

    anomalies = (
        res_texte.get("anomalies", []) +
        res_visuel.get("anomalies", []) +
        res_freq.get("anomalies", []) +
        res_cnn.get("anomalies", [])
    )

    poids_valides = {k: v for k, v in POIDS_MODULES.items() if scores.get(k) is not None}
    score_global = int(
        sum(scores[k] * POIDS_MODULES[k] for k in poids_valides) /
        sum(POIDS_MODULES[k] for k in poids_valides)
    ) if poids_valides else 0

    decision, confiance, recommandation = prendre_decision(scores, anomalies)

    is_genuine = decision == "AUTHENTIQUE"
    confidence_pct = score_global

    ressource = {
        "analysis_uuid": analyse_id,
        "timestamp": timestamp,
        "decision": decision,
        "is_genuine": is_genuine,
        "score_global": score_global,
        "confidence": confidence_pct,
        "niveau_confiance": confiance,
        "recommandation": recommandation,
        "etat_billet": {
            "niveau_usure": usure["niveau"],
            "coefficient_usure": usure["coefficient"],
        },
        "identification": {
            "emetteur": res_texte.get("emetteur", "Inconnu"),
            "devise": res_texte.get("devise", "Inconnue"),
            "numero_serie": res_texte.get("numero_serie", "Non détecté"),
            "valeur_nominale": res_texte.get("valeur"),
        },
        "anomalies_detectees": anomalies if anomalies else ["Aucune anomalie détectée"],
        "scores_par_module": {
            "texte_ocr": f"{res_texte['score']}%",
            "analyse_visuelle": f"{res_visuel['score']}%",
            "analyse_fft": f"{res_freq['score']}%",
            "reseau_neurones": f"{res_cnn['score']}%" if res_cnn.get("disponible") else "Non entraîné",
        },
    }

    return ressource
