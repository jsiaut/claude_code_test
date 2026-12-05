# Consignes pour Claude Code

Dépôt public. Ce fichier résume les invariants d'exploitation ; en cas d'écart, `SPEC.md`, `decisions.md` et
`config.yaml` l'emportent (D-0079). Le dépôt, ses décisions et les rapports à l'utilisateur sont en français.

## Avant de commencer

- Lire `delta.md` (ce qui a changé à la dernière exécution), puis `README.md` (prérequis) et `RUNBOOK.md`, le mode
  d'emploi : session neuve, mise à jour pas à pas, lecture, intégration, reconstruction (D-0087).
- `decisions.md` est chronologique et long : y chercher une décision par son numéro (`grep -n "D-0078"`), sans le
  lire d'un bloc. La dernière dit où en est le travail.
- Conteneur neuf : ni `db/` ni `cache/`. Rien ne s'assemble ni ne se rend avant leur reconstruction :
  `make rebuild REF=<commit des tables>`, en une commande et six heures environ (`RUNBOOK.md`, § 6 ; D-0091). Une
  session reprise garde son conteneur : vérifier `ls db cache` avant de reconstruire.

## Invariants

- L'as_of n'a qu'une source, la clé `as_of` de `config.yaml`, jamais la date du jour (D-0073).
- Réseau SEC (§9.5, D-0088) : une seule commande réseau à la fois, 2 requêtes par seconde au plus (`network` de
  `config.yaml`), une pause d'au moins 10 minutes après un refus (403 ou 429), aucun changement d'identité. Le client
  fait la pause lui-même ; après trois pauses sans succès, la commande s'arrête et ne se relance pas sans en chercher
  la cause. Chaque requête va au journal (`journal.jsonl`).
- User-Agent : `secrets/user_agent.txt` (non versionné) ou `SEC_USER_AGENT`, envoyé aux seuls hôtes de la SEC. Ne
  jamais afficher ce fichier, ni écrire l'adresse de contact dans le dépôt (contrôle sous « Git »). L'adresse de
  courriel du compte de l'utilisateur ne va ni dans le dépôt ni dans une requête.
- Les critères des annexes E et F et les seuils sont commités avant toute requête ; tout changement ultérieur est
  signalé dans la note (§11.1, annexe B).
- Aucune ligne chargée ne nomme une personne physique (contrepartie, payeur, receveur, citation, note) : la fonction
  remplace le nom, une citation se réduit à un passage sans nom (D-0078). Gardes : à la soumission d'une ligne
  (`pipeline/guards.py`, D-0087), puis sur la table assemblée (`tests/test_d0078.py`).

## Méthode

- Chaque décision va dans `decisions.md` sous le numéro suivant (D-nnnn) : origine, constat, règles fixées avant
  tout tirage, toute lecture et tout changement de code, puis résultats. Un écart à une règle s'y consigne.
- Volume mesuré et consigné avant toute lecture. L'exécutant lit lui-même, un bloc à la fois, d'après les guides
  `work/guide_lecture_text.md` et `work/guide_lecture_discovery.md` (`python3 -m pipeline.reader open-pass`, puis
  `status`, `next`, `submit` ; `lot` et `submit-lot` pour les petits blocs). Jamais de sous-agent : ils consomment
  les limites d'usage de l'utilisateur.
- Gardes de lecture (D-0087) : une alerte de montant se corrige ou se confirme (`submit --confirm`) ; `make
  read-check` passe sur les lignes de l'as_of avant le réassemblage.
- Relecture : une liste `work/lists/<nom>.txt` et sa passe `work/tmp/run_<nom>.json`, avec `--list` ; la passe la
  plus récente remplace l'ancienne au chargement. Une passe sans lecture nouvelle (correction) s'inscrit dans
  `reading.correction_passes` de `config.yaml` (D-0078).
- `assemble` (10 à 15 minutes) puis `render`, en arrière-plan, jamais en même temps. Après un réassemblage,
  comparer les tables à celles du commit précédent (`make compare`) et expliquer chaque écart dans la décision.
- `make state` avant de commiter des tables : `state/` porte les files, les manifestes des catalogues et les listes
  des montages qui ne se recalculent pas, sans aucun texte de dépôt (D-0091). Il se commite avec les tables.

## Git

- `make check` (ruff, puis les tests) avant chaque commit ; le crochet le lance une fois activé dans le clone :
  `git config core.hooksPath .githooks`.
- `make check` cherche aussi l'adresse de contact dans l'index, et le crochet refuse le commit qui la porterait
  (`tests/test_d0087.py`, D-0087). Sans User-Agent fourni, ce contrôle saute.
- Ni pull request, ni tâche planifiée de l'exécution périodique (§11.5), sans demande de l'utilisateur.
- Clone partiel (`git clone --filter=blob:none`) ou complet, jamais `--depth 1` (README, D-0079).
- La branche par défaut porte le dernier état validé ; une session travaille sur la sienne, partie de celle-là.
  Changer de branche par défaut ou supprimer une branche est un geste de l'utilisateur : la session ne peut pas
  écrire les réglages du dépôt (D-0096).
- Rapports à l'utilisateur : courts, en français.
