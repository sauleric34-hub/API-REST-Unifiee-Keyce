"""
Application Unifiée — Gestion de Notes & Détection de Faux Billets
Backend Flask avec :
  - Versionnage API (/api/v1)
  - Authentification JWT (JSON Web Tokens)
  - Autorisation par rôles (professeur / etudiant)
  - Persistance SQLite avec validation stricte
  - Spécification OpenAPI 3.0 (Swagger UI via Flasgger)
  - Intégration du service de détection de faux billets (CNN + OCR + FFT)
  - HATEOAS & gestion d'erreurs RFC 7807
"""

from flask import Flask, request, jsonify, make_response
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required,
    get_jwt_identity, get_jwt
)
from flask_cors import CORS
from functools import wraps
from datetime import timedelta
import os
import uuid
import logging
from logging.handlers import RotatingFileHandler

import database
import detection_service

# ═══════════════════════════════════════════════════════════════
# INITIALISATION FLASK
# ═══════════════════════════════════════════════════════════════

app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', 'super-secret-keyce-b2-2026')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=4)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max upload

jwt = JWTManager(app)
CORS(app)

# Swagger / Flasgger
from flasgger import Swagger
swagger = Swagger(app, template_file='openapi.yaml')

API_VERSION = "v1"
BASE = f"/api/{API_VERSION}"

# ── Configuration des Logs ──
os.makedirs("logs", exist_ok=True)
log_file = os.path.join("logs", "server.log")
file_handler = RotatingFileHandler(log_file, maxBytes=1024 * 1024, backupCount=5)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s | %(levelname)-8s | %(message)s', '%Y-%m-%d %H:%M:%S'
))
file_handler.setLevel(logging.INFO)
app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)

# Log des requêtes entrantes
@app.before_request
def log_request_info():
    if request.path.startswith('/api/'):
        app.logger.info(f"Requête {request.method} {request.url}")


# ═══════════════════════════════════════════════════════════════
# UTILITAIRES
# ═══════════════════════════════════════════════════════════════

def reponse_erreur(status, titre, detail):
    """Réponse d'erreur standardisée RFC 7807."""
    corps = {
        "type": f"https://api.gestion-notes.keyce/problemes/{status}",
        "titre": titre,
        "statut": status,
        "detail": detail,
        "instance": request.path,
    }
    reponse = make_response(jsonify(corps), status)
    reponse.headers['Content-Type'] = 'application/problem+json'
    return reponse


def role_requis(role):
    """Décorateur pour vérifier le rôle de l'utilisateur."""
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            if claims.get("role") != role:
                return reponse_erreur(403, "Accès refusé",
                                      f"Cette action est réservée aux utilisateurs avec le rôle '{role}'.")
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# ═══════════════════════════════════════════════════════════════
# AUTHENTIFICATION — /api/v1/auth
# ═══════════════════════════════════════════════════════════════

@app.route(f'{BASE}/auth/register', methods=['POST'])
def inscription():
    """
    POST /api/v1/auth/register
    Inscription d'un nouvel utilisateur (professeur ou étudiant).
    """
    donnees = request.get_json(silent=True)
    if not donnees:
        return reponse_erreur(400, "Données manquantes", "Le corps de la requête JSON est requis.")

    champs_requis = ["username", "password", "role", "first_name", "last_name"]
    for champ in champs_requis:
        if champ not in donnees or not donnees[champ]:
            return reponse_erreur(400, "Champ manquant", f"Le champ '{champ}' est requis.")

    if donnees["role"] not in ("professeur", "etudiant"):
        return reponse_erreur(400, "Rôle invalide", "Le rôle doit être 'professeur' ou 'etudiant'.")

    if len(donnees["password"]) < 4:
        return reponse_erreur(400, "Mot de passe trop court", "Le mot de passe doit contenir au moins 4 caractères.")

    utilisateur = database.creer_utilisateur(
        donnees["username"], donnees["password"], donnees["role"],
        donnees["first_name"], donnees["last_name"]
    )

    if not utilisateur:
        return reponse_erreur(409, "Utilisateur existant",
                              f"Le nom d'utilisateur '{donnees['username']}' est déjà pris.")

    return make_response(jsonify({
        "message": "Utilisateur créé avec succès",
        "user_id": utilisateur["id"],
        "username": utilisateur["username"],
        "role": utilisateur["role"],
    }), 201)


@app.route(f'{BASE}/auth/login', methods=['POST'])
def connexion():
    """
    POST /api/v1/auth/login
    Connexion et récupération du token JWT.
    """
    donnees = request.get_json(silent=True)
    if not donnees or "username" not in donnees or "password" not in donnees:
        return reponse_erreur(400, "Données manquantes", "Les champs 'username' et 'password' sont requis.")

    utilisateur = database.authentifier_utilisateur(donnees["username"], donnees["password"])
    if not utilisateur:
        return reponse_erreur(401, "Identifiants incorrects",
                              "Le nom d'utilisateur ou le mot de passe est incorrect.")

    # Créer le token JWT avec les claims personnalisés (rôle)
    additional_claims = {"role": utilisateur["role"], "name": f"{utilisateur['first_name']} {utilisateur['last_name']}"}
    access_token = create_access_token(
        identity=str(utilisateur["id"]),
        additional_claims=additional_claims
    )

    return jsonify({
        "access_token": access_token,
        "user_id": utilisateur["id"],
        "role": utilisateur["role"],
        "message": f"Bienvenue {utilisateur['first_name']} !"
    })


# ═══════════════════════════════════════════════════════════════
# ÉTUDIANTS — /api/v1/students
# ═══════════════════════════════════════════════════════════════

@app.route(f'{BASE}/students', methods=['GET'])
@jwt_required()
def lister_etudiants():
    """GET /api/v1/students — Liste tous les étudiants."""
    etudiants = database.lister_etudiants()
    return jsonify(etudiants)


@app.route(f'{BASE}/students', methods=['POST'])
@role_requis('professeur')
def creer_etudiant():
    """POST /api/v1/students — Ajouter un étudiant (professeur uniquement)."""
    donnees = request.get_json(silent=True)
    if not donnees:
        return reponse_erreur(400, "Données manquantes", "Le corps JSON est requis.")

    if not donnees.get("first_name") or not donnees.get("last_name"):
        return reponse_erreur(400, "Champs manquants", "Les champs 'first_name' et 'last_name' sont requis.")

    etudiant = database.creer_etudiant(
        donnees["first_name"], donnees["last_name"],
        donnees.get("grade_level", "Bachelor 2"),
        donnees.get("user_id")
    )
    return make_response(jsonify(etudiant), 201)


@app.route(f'{BASE}/students/<int:student_id>', methods=['GET'])
@jwt_required()
def obtenir_etudiant(student_id):
    """GET /api/v1/students/{id} — Détails d'un étudiant."""
    etudiant = database.obtenir_etudiant(student_id)
    if not etudiant:
        return reponse_erreur(404, "Étudiant introuvable",
                              f"Aucun étudiant trouvé avec l'ID {student_id}.")
    return jsonify(etudiant)


@app.route(f'{BASE}/students/<int:student_id>', methods=['PUT'])
@role_requis('professeur')
def modifier_etudiant(student_id):
    """PUT /api/v1/students/{id} — Modifier un étudiant (professeur uniquement)."""
    donnees = request.get_json(silent=True)
    if not donnees:
        return reponse_erreur(400, "Données manquantes", "Le corps JSON est requis.")

    etudiant = database.modifier_etudiant(
        student_id, donnees.get("first_name"),
        donnees.get("last_name"), donnees.get("grade_level")
    )
    if not etudiant:
        return reponse_erreur(404, "Étudiant introuvable",
                              f"Aucun étudiant trouvé avec l'ID {student_id}.")
    return jsonify(etudiant)


@app.route(f'{BASE}/students/<int:student_id>', methods=['DELETE'])
@role_requis('professeur')
def supprimer_etudiant(student_id):
    """DELETE /api/v1/students/{id} — Supprimer un étudiant (professeur uniquement)."""
    if not database.supprimer_etudiant(student_id):
        return reponse_erreur(404, "Étudiant introuvable",
                              f"Aucun étudiant trouvé avec l'ID {student_id}.")
    return make_response('', 204)


# ═══════════════════════════════════════════════════════════════
# NOTES — /api/v1/grades
# ═══════════════════════════════════════════════════════════════

@app.route(f'{BASE}/grades', methods=['GET'])
@jwt_required()
def lister_notes():
    """
    GET /api/v1/grades
    Un professeur voit toutes les notes.
    Un étudiant ne voit que ses propres notes.
    """
    claims = get_jwt()
    user_id = int(get_jwt_identity())

    if claims.get("role") == "etudiant":
        # Trouver le student_id lié à ce user_id
        etudiant = database.obtenir_etudiant_par_user_id(user_id)
        if not etudiant:
            return jsonify([])
        notes = database.lister_notes(student_id=etudiant["id"])
    else:
        notes = database.lister_notes()

    return jsonify(notes)


@app.route(f'{BASE}/grades', methods=['POST'])
@role_requis('professeur')
def creer_note():
    """POST /api/v1/grades — Ajouter une note (professeur uniquement)."""
    donnees = request.get_json(silent=True)
    if not donnees:
        return reponse_erreur(400, "Données manquantes", "Le corps JSON est requis.")

    champs = ["student_id", "subject", "score"]
    for champ in champs:
        if champ not in donnees:
            return reponse_erreur(400, "Champ manquant", f"Le champ '{champ}' est requis.")

    # Validation du score (entre 0 et 20)
    try:
        score = float(donnees["score"])
        if score < 0 or score > 20:
            return reponse_erreur(400, "Score invalide", "Le score doit être entre 0 et 20.")
    except (ValueError, TypeError):
        return reponse_erreur(400, "Score invalide", "Le score doit être un nombre.")

    # Vérifier que l'étudiant existe
    if not database.obtenir_etudiant(donnees["student_id"]):
        return reponse_erreur(404, "Étudiant introuvable",
                              f"Aucun étudiant trouvé avec l'ID {donnees['student_id']}.")

    prof_id = int(get_jwt_identity())
    note = database.creer_note(donnees["student_id"], donnees["subject"], score, prof_id)
    return make_response(jsonify(note), 201)


@app.route(f'{BASE}/grades/<int:grade_id>', methods=['PUT'])
@role_requis('professeur')
def modifier_note(grade_id):
    """PUT /api/v1/grades/{id} — Modifier une note (professeur uniquement)."""
    donnees = request.get_json(silent=True)
    if not donnees:
        return reponse_erreur(400, "Données manquantes", "Le corps JSON est requis.")

    if "score" in donnees:
        try:
            score = float(donnees["score"])
            if score < 0 or score > 20:
                return reponse_erreur(400, "Score invalide", "Le score doit être entre 0 et 20.")
        except (ValueError, TypeError):
            return reponse_erreur(400, "Score invalide", "Le score doit être un nombre.")
    else:
        score = None

    note = database.modifier_note(grade_id, donnees.get("subject"), score)
    if not note:
        return reponse_erreur(404, "Note introuvable",
                              f"Aucune note trouvée avec l'ID {grade_id}.")
    return jsonify(note)


@app.route(f'{BASE}/grades/<int:grade_id>', methods=['DELETE'])
@role_requis('professeur')
def supprimer_note(grade_id):
    """DELETE /api/v1/grades/{id} — Supprimer une note (professeur uniquement)."""
    if not database.supprimer_note(grade_id):
        return reponse_erreur(404, "Note introuvable",
                              f"Aucune note trouvée avec l'ID {grade_id}.")
    return make_response('', 204)


# ═══════════════════════════════════════════════════════════════
# DÉTECTION DE FAUX BILLETS — /api/v1/detection
# ═══════════════════════════════════════════════════════════════

@app.route(f'{BASE}/detection', methods=['POST'])
@role_requis('professeur')
def analyser_billet():
    """
    POST /api/v1/detection
    Passerelle vers le service de détection de faux billets.
    Flux : Requête utilisateur -> Contrôleur Flask -> Service de détection -> Réponse.
    Réservé aux professeurs.
    """
    if 'file' not in request.files:
        return reponse_erreur(400, "Fichier manquant",
                              "Le champ 'file' (image du billet) est requis en multipart/form-data.")

    fichier = request.files['file']
    if fichier.filename == '':
        return reponse_erreur(400, "Fichier vide", "Aucun fichier sélectionné.")

    # Vérifier l'extension
    ext = os.path.splitext(fichier.filename)[1].lower()
    if ext not in ('.jpg', '.jpeg', '.png', '.bmp', '.webp'):
        return reponse_erreur(400, "Format invalide",
                              "Formats acceptés : .jpg, .jpeg, .png, .bmp, .webp")

    # Sauvegarder temporairement
    os.makedirs("uploads", exist_ok=True)
    nom_unique = f"{uuid.uuid4().hex}{ext}"
    chemin = os.path.join("uploads", nom_unique)
    fichier.save(chemin)

    # ── Appel au service de détection ──
    resultat = detection_service.analyser_billet(chemin)

    if "erreur" in resultat:
        return reponse_erreur(422, "Image non exploitable", resultat["erreur"])

    # Ajouter le chemin du fichier sauvegardé pour pouvoir le récupérer dans le PDF
    resultat["chemin_serveur"] = chemin

    # Sauvegarder en base de données
    prof_id = int(get_jwt_identity())
    database.sauvegarder_detection(
        analysis_uuid=resultat["analysis_uuid"],
        image_name=fichier.filename,
        is_genuine=resultat["is_genuine"],
        confidence=resultat["confidence"],
        decision=resultat["decision"],
        score_global=resultat["score_global"],
        prof_id=prof_id,
        details=resultat
    )

    return make_response(jsonify(resultat), 200)


@app.route(f'{BASE}/detection', methods=['GET'])
@jwt_required()
def historique_detections():
    """
    GET /api/v1/detection
    Historique des analyses de billets.
    Accessible aux professeurs ET aux étudiants.
    """
    detections = database.lister_detections()
    return jsonify(detections)


# ═══════════════════════════════════════════════════════════════
# SANTÉ DE L'API
# ═══════════════════════════════════════════════════════════════

@app.route(f'{BASE}/sante', methods=['GET'])
def sante():
    """GET /api/v1/sante — Vérification de l'état de l'API."""
    corps = {
        "statut": "OK",
        "version_api": API_VERSION,
        "modules": {
            "authentification": "JWT",
            "base_de_donnees": "SQLite",
            "detection_billets": "actif",
            "cnn": "actif" if detection_service.CNN_ENTRAINE else "non_entraine",
        },
        "_links": {
            "auth_register": {"href": f"{BASE}/auth/register", "methode": "POST"},
            "auth_login":    {"href": f"{BASE}/auth/login",    "methode": "POST"},
            "students":      {"href": f"{BASE}/students",      "methode": "GET"},
            "grades":        {"href": f"{BASE}/grades",        "methode": "GET"},
            "detection":     {"href": f"{BASE}/detection",     "methode": "POST"},
        }
    }
    return jsonify(corps)


@app.route(f'{BASE}/logs', methods=['GET'])
@role_requis('professeur')
def lire_logs():
    """
    GET /api/v1/logs
    Retourne les 100 dernières lignes du fichier de logs.
    Réservé aux professeurs.
    """
    chemin_log = os.path.join("logs", "server.log")
    if not os.path.exists(chemin_log):
        return jsonify([])
    
    try:
        with open(chemin_log, 'r', encoding='utf-8') as f:
            lignes = f.readlines()
            return jsonify(lignes[-100:])
    except Exception as e:
        return reponse_erreur(500, "Erreur lecture logs", str(e))


# ═══════════════════════════════════════════════════════════════
# GESTIONNAIRES D'ERREURS GLOBAUX
# ═══════════════════════════════════════════════════════════════

@app.errorhandler(404)
def non_trouve(e):
    return reponse_erreur(404, "Ressource introuvable",
                          f"L'URI '{request.path}' n'existe pas.")

@app.errorhandler(405)
def methode_non_autorisee(e):
    return reponse_erreur(405, "Méthode non autorisée",
                          f"La méthode '{request.method}' n'est pas supportée sur '{request.path}'.")

@app.errorhandler(413)
def payload_trop_grand(e):
    return reponse_erreur(413, "Fichier trop volumineux",
                          "La taille maximale acceptée est 16 MB.")

@app.errorhandler(422)
def erreur_validation(e):
    return reponse_erreur(422, "Erreur de validation", str(e))

@app.errorhandler(500)
def erreur_serveur(e):
    return reponse_erreur(500, "Erreur interne", "Une erreur inattendue s'est produite.")


# ═══════════════════════════════════════════════════════════════
# DÉMARRAGE
# ═══════════════════════════════════════════════════════════════

if __name__ == '__main__':
    os.makedirs("uploads", exist_ok=True)

    print("=" * 60)
    print("  APPLICATION UNIFIÉE — Gestion de Notes & Détection")
    print("  Keyce Bachelor 2 — API REST")
    print("=" * 60)
    print(f"  API REST : https://localhost:5000{BASE}/")
    print(f"  Swagger  : https://localhost:5000/apidocs")
    print(f"  CNN      : {'OK' if detection_service.CNN_ENTRAINE else 'Non entraîné'}")
    print("-" * 60)
    print(f"  AUTH  POST   {BASE}/auth/register")
    print(f"  AUTH  POST   {BASE}/auth/login")
    print(f"  CRUD  GET    {BASE}/students")
    print(f"  CRUD  POST   {BASE}/students")
    print(f"  CRUD  GET    {BASE}/students/{{id}}")
    print(f"  CRUD  PUT    {BASE}/students/{{id}}")
    print(f"  CRUD  DELETE {BASE}/students/{{id}}")
    print(f"  CRUD  GET    {BASE}/grades")
    print(f"  CRUD  POST   {BASE}/grades")
    print(f"  CRUD  PUT    {BASE}/grades/{{id}}")
    print(f"  CRUD  DELETE {BASE}/grades/{{id}}")
    print(f"  DET   POST   {BASE}/detection")
    print(f"  DET   GET    {BASE}/detection")
    print(f"  INFO  GET    {BASE}/sante")
    print("=" * 60)

    # Lancement avec HTTPS (certificat généré à la volée)
    app.run(debug=True, port=5000, host='0.0.0.0', ssl_context='adhoc')
