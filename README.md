# Unified Academic & Detection API

Ce projet est une solution unifiée répondant aux exigences du module "API REST" (Keyce Bachelor 2). Il fusionne la **gestion des notes des étudiants** et un **système de détection de faux billets** au sein d'une même API Flask robuste, sécurisée (HTTPS) et documentée (OpenAPI).

## 🚀 Fonctionnalités Principales

1. **Architecture API-First & OpenAPI** : 
   - L'ensemble des routes est défini par le contrat `openapi.yaml`.
   - Documentation interactive Swagger UI accessible sur `/apidocs`.
2. **Authentification & RBAC (Role-Based Access Control)** :
   - Sécurisation via JSON Web Tokens (JWT).
   - Rôles stricts : Les Professeurs ont tous les droits (CRUD, Détection), les Étudiants sont en lecture seule pour leurs propres notes.
3. **Gestion Académique (CRUD)** :
   - Gestion des étudiants et des notes via une base de données SQLite.
4. **Détection de Faux Billets** :
   - Pipeline d'analyse d'image (Contraste, Trame, Feutre).
   - Heuristiques de secours en l'absence de bibliothèques ML (TensorFlow/EasyOCR).
5. **Interface Graphique Riche (Tkinter)** :
   - Client lourd communiquant exclusivement via l'API (HTTPS).
   - Génération de rapports d'analyse au format PDF.
   - Consultation des logs serveur intégrée.

## 🛠️ Technologies Utilisées

- **Backend** : Python, Flask, Flask-JWT-Extended, Flasgger, SQLite3
- **Frontend** : Python Tkinter, ttk (Themed Tkinter)
- **Détection & Image** : OpenCV, NumPy, Pillow, FPDF2 (pour les rapports PDF)

## 📦 Installation & Démarrage

### 1. Prérequis
- Python 3.9+
- Git

### 2. Cloner le dépôt et installer les dépendances
```bash
git clone <URL_DU_DEPOT>
cd app_api_finale
python -m venv .venv

# Activation (Windows)
.venv\Scripts\activate
# Activation (Linux/Mac)
source .venv/bin/activate

pip install -r requirements.txt
```

*(Si vous souhaitez utiliser l'analyse ML avancée, installez également `tensorflow` et `easyocr` : `pip install tensorflow easyocr`).*

### 3. Lancer le Serveur API
```bash
python app.py
```
*Le serveur démarrera en HTTPS sur `https://127.0.0.1:5000`.*

### 4. Lancer l'Interface Graphique (Client Tkinter)
Dans un nouveau terminal (avec l'environnement virtuel activé) :
```bash
python gui_tkinter.py
```

## 🧪 Tests via Postman

Une collection Postman complète est incluse dans le projet : `postman_collection.json`.
1. Importez le fichier dans Postman.
2. Assurez-vous de **désactiver la vérification SSL** dans les paramètres Postman (car l'API utilise un certificat SSL auto-signé).
3. Utilisez la requête `/auth/login` pour récupérer un Token, qui sera automatiquement injecté dans les requêtes suivantes grâce aux variables d'environnement Postman.

## 👥 Comptes par défaut (Base de données locale)

- **Professeur** : `prof_jean` / `keyce2026`
- **Étudiant** : *Créez un compte depuis l'interface ou Postman en assignant le rôle `etudiant`.*

## 📜 Structure du Projet

- `app.py` : Serveur Flask, contrôleurs et endpoints API.
- `database.py` : Modèles SQLite et accès aux données.
- `detection_service.py` : Logique métier et pipeline de détection d'images.
- `gui_tkinter.py` : Client lourd Tkinter.
- `openapi.yaml` : Contrat OpenAPI / Swagger.
- `requirements.txt` : Dépendances Python.
