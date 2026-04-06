# Deal Hunter

Systeme de detection automatique de bonnes affaires sur les plateformes de vente en ligne.

## Fonctionnalites

- Scan en continu de 5 plateformes (eBay, LeBonCoin, Vinted, Interencheres, Catawiki)
- Scoring intelligent (13 signaux dont 8 "signaux caches")
- Alertes temps reel (Telegram, Discord, Email)
- Dashboard de monitoring
- Analyse d'images par IA (Claude)

## Architecture

```
deal-hunter/
├── backend/              # FastAPI + Celery
│   ├── app/
│   │   ├── scrapers/     # 5 scrapers de plateformes
│   │   ├── scoring/      # Moteur de scoring + signaux
│   │   ├── alerts/       # Notifications multi-canal
│   │   ├── ai/           # Analyse d'images Claude
│   │   ├── api/          # Routes REST
│   │   └── models/       # Modeles SQLAlchemy
│   └── tests/
├── frontend/             # Next.js Dashboard
└── docker-compose.yml
```

## Demarrage rapide

### Prerequis

- Docker + Docker Compose
- Ou : Python 3.12+, Node.js 20+, PostgreSQL 16, Redis

### Avec Docker

```bash
cp .env.example .env
# Remplir les cles API dans .env
docker-compose up
```

### Sans Docker

**Backend :**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate    # Linux/macOS
# .venv\Scripts\activate     # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Worker Celery :**

```bash
cd backend
celery -A app.worker worker --loglevel=info
```

**Frontend :**

```bash
cd frontend
npm install
npm run dev
```

## Configuration

| Variable | Description | Requis |
|---|---|---|
| `DATABASE_URL` | URL de connexion PostgreSQL | Oui |
| `REDIS_URL` | URL de connexion Redis | Oui |
| `EBAY_APP_ID` | Cle API eBay (Browse API) | Oui |
| `EBAY_CERT_ID` | Secret API eBay | Oui |
| `ANTHROPIC_API_KEY` | Cle API Claude (analyse images) | Phase 3 |
| `TELEGRAM_BOT_TOKEN` | Token du bot Telegram | Non |
| `TELEGRAM_CHAT_ID` | ID du chat Telegram cible | Non |
| `DISCORD_WEBHOOK_URL` | URL webhook Discord | Non |
| `SMTP_HOST` | Serveur SMTP pour emails | Non |
| `SMTP_PORT` | Port SMTP | Non |
| `SMTP_USER` | Utilisateur SMTP | Non |
| `SMTP_PASSWORD` | Mot de passe SMTP | Non |
| `ALERT_EMAIL_TO` | Adresse email destinataire | Non |
| `SCORE_THRESHOLD_ALERT` | Seuil score alerte immediate (defaut: 70) | Non |
| `SCORE_THRESHOLD_DIGEST` | Seuil score digest quotidien (defaut: 50) | Non |

## Signaux de scoring

### Signaux standards (5)

| Signal | Poids | Description |
|---|---|---|
| Ecart prix/valeur marche | Eleve | Difference entre prix demande et valeur reelle estimee |
| Vendeur particulier | Moyen | Le vendeur n'est pas un professionnel |
| Peu de vues/encheres | Moyen | L'annonce a peu de visibilite |
| Fin d'enchere imminente | Eleve | Enchere proche de la fin sans encherisseur |
| Photos de mauvaise qualite | Faible | Le vendeur ne sait pas valoriser son article |

### Signaux caches (8) — le vrai alpha

| Signal | Poids | Description |
|---|---|---|
| Marque mal orthographiee | Eleve | Ex: "Rollex", "Adiddas" — le vendeur n'a pas cherche la valeur reelle |
| Titre incomplet ou vague | Moyen | Le vendeur ne sait pas ce qu'il vend |
| Edition limitee non mentionnee | Eleve | Variante rare visible dans les photos mais absente du titre |
| Mauvaise categorie | Moyen | Article de valeur poste dans une categorie generique |
| Vintage mal date | Moyen | Article ancien decrit comme recent |
| Lot sous-evalue | Eleve | Plusieurs pieces vendues ensemble valant plus separement |
| Patine valorisable | Faible | Usure percue comme defaut mais qui augmente la valeur |
| Indice de provenance | Moyen | Etiquette, tampon ou boite d'origine visible mais non mentionne |

## Pipeline de traitement

```
Nouvelle annonce detectee
    → Estimation valeur marche reelle
    → Analyse des signaux (texte + photos)
    → Score 0-100
    → Si score >= 70 : alerte immediate
    → Si score 50-69 : digest quotidien
    → Stockage en base dans tous les cas
```

## Phases de developpement

| Phase | Contenu | Statut |
|---|---|---|
| Phase 1 | eBay — validation pipeline bout en bout | En cours |
| Phase 2 | LeBonCoin + Vinted — vendeurs particuliers | A venir |
| Phase 3 | Interencheres + Catawiki + analyse visuelle IA | A venir |
| Phase 4 | Dashboard Next.js | A venir |

## Tests

```bash
cd backend && pytest -v
```
