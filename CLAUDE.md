# Deal Hunter — CLAUDE.md

## Ce que fait ce projet

Un système qui scanne en continu les plateformes de vente entre particuliers et les sites d'enchères pour détecter des articles sous-évalués, et alerte en temps réel quand une opportunité est trouvée.

**Règle fondatrice : zéro hypothèse, zéro interpolation.** Si une donnée est absente, elle est absente. On ne comble jamais un champ manquant silencieusement. On logue le manque et on continue.

---

## Cible finale

Le système couvre simultanément ces 5 plateformes en régime nominal :

| Plateforme | Type |
|---|---|
| eBay | Enchères + vente fixe |
| LeBonCoin | Vente entre particuliers |
| Vinted | Vente entre particuliers |
| Interenchères | Enchères physiques numérisées |
| Catawiki | Enchères spécialisées |

Chaque source est indépendante. Un article entrant depuis n'importe quelle source passe par le même pipeline de scoring.

---

## Ce qui fait l'avantage compétitif

L'alpha ne vient pas du prix affiché — tous les acheteurs le voient. Il vient de **signaux que le vendeur lui-même n'a pas vus**.

### Signaux standards
- Écart entre prix demandé et valeur marché réelle
- Vendeur particulier (pas pro)
- Peu de vues ou d'enchères
- Fin d'enchère imminente sans enchérisseur
- Photos de mauvaise qualité (vendeur qui ne sait pas valoriser)

### Signaux cachés — le vrai alpha
Ces signaux cherchent ce que le vendeur ne sait pas qu'il possède :

- **Marque mal orthographiée** — le vendeur n'a pas cherché la valeur réelle (ex: "Rollex", "Adiddas")
- **Titre incomplet ou vague** — le vendeur ne sait pas ce qu'il vend
- **Édition limitée non mentionnée** — variante rare visible dans les photos mais absente du titre
- **Mauvaise catégorie** — article de valeur posté dans une catégorie générique
- **Vintage mal daté** — article ancien décrit comme récent par un vendeur qui ne reconnaît pas l'époque
- **Lot sous-évalué** — plusieurs pièces vendues ensemble alors qu'elles valent plus séparément
- **Patine valorisable** — usure perçue comme un défaut par le vendeur mais qui augmente la valeur (cuir, denim, céramique)
- **Indice de provenance** — étiquette, tampon, boîte d'origine visible dans les photos mais non mentionné

---

## Pipeline de traitement

```
Nouvelle annonce détectée
    → Estimation valeur marché réelle
    → Analyse des signaux (texte + photos)
    → Score 0–100
    → Si score ≥ 70 : alerte immédiate
    → Si score 50–69 : digest quotidien
    → Stockage en base dans tous les cas
```

---

## Output attendu

### Alerte (score ≥ 70)
Message envoyé immédiatement avec : titre, prix demandé, valeur marché estimée, écart en %, liste des signaux détectés avec niveau de confiance, lien direct vers l'annonce.

### Dashboard
Vue temps réel de tous les deals scorés, filtrables par source, score, catégorie et date.

---

## Ordre de build

**Phase 1 — Validation bout en bout (eBay)**
eBay dispose d'une API officielle — c'est le point de départ sans friction pour valider le pipeline complet. Objectif : détecter un deal, le scorer, et recevoir l'alerte en moins de 10 min.

**Phase 2 — Particuliers**
LeBonCoin et Vinted sont les gisements de pépites les plus riches : les vendeurs y sont les moins informés sur la valeur réelle de ce qu'ils vendent.

**Phase 3 — Enchères spécialisées + analyse visuelle**
Interenchères et Catawiki. Activer l'analyse des photos par IA uniquement une fois le scoring calibré sur des vrais deals.

**Phase 4 — Dashboard**
Interface de visualisation et de suivi.

---

## Comportement de Claude Code

### Autonomie totale sur
- L'architecture technique, le choix des librairies, la structure des fichiers
- L'écriture des tests
- Les décisions d'implémentation

### Demander avant de
- Modifier les signaux de scoring ou leurs poids
- Ajouter une nouvelle source non listée ci-dessus
- Changer la définition du score ou les seuils d'alerte

### Jamais
- Combler un champ manquant par une valeur inventée
- Logger des credentials
