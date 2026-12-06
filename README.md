# MiniMax H3 Auto Context — faire des vidéos longues dans ComfyUI

🇫🇷 Français · 🇬🇧 [English](README.en.md)

**En une phrase :** ce pack ajoute à ComfyUI des nodes qui fabriquent des vidéos
**MiniMax H3** de 20, 30 ou 60 secondes en ne te demandant que deux choses :
**combien de secondes** et **en combien de plans**.

Tu n'as aucun calcul de fenêtres de contexte à faire : le node trouve tout seul
les bons réglages, découpe la vidéo, et met le bon prompt sur le bon moment.

## 1. Le problème que ça résout

MiniMax H3 est un modèle vidéo + audio qui génère des clips de **5 à 15 secondes**.
Pour aller au-delà, ComfyUI utilise des **fenêtres de contexte** : la vidéo est
découpée en plusieurs clips qui se chevauchent légèrement, et chaque clip reprend
la fin du précédent pour garder une continuité.

En pratique, ce découpage se règle avec deux nombres (`context_length` et
`context_overlap`) qu'il faut calculer à la main pour :

- tomber **pile** sur le nombre de plans voulu ;
- garder une fenêtre assez petite pour la VRAM ;
- écrire **un prompt différent par fenêtre**.

C'est fastidieux et la moindre erreur donne une vidéo cassée ou un prompt
appliqué au mauvais moment.

**Ce pack fait ce calcul à ta place.** Tu choisis `20` secondes et `5`
séquences ; le node en déduit qu'il faut une fenêtre de 5,88 s avec 1,63 s de
recouvrement, applique les context windows au modèle, et associe tes 5 blocs de
prompt aux 5 fenêtres dans l'ordre.

---

## 2. Ce que contient le pack

Trois nodes, dans la catégorie `model/patch/minimax` :

| Node affiché dans ComfyUI | Rôle |
|---|---|
| **MiniMax H3 Auto Context (durée + séquences)** | Le node principal : durée + nombre de séquences + prompts → modèle patché, conditionnement, latent vidéo/audio. |
| **MiniMax H3 Auto Context Ref (durée + séquences + références)** | Le même, pour le mode **full-reference** : en plus des images, une vidéo et des audios de référence. |
| **MiniMax H3 Window Prompts** | Version manuelle : tu fournis toi-même `context_length` / `context_overlap`. Sert seulement à expérimenter, les workflows fournis ne l'utilisent pas. |

Le node principal renvoie quatre sorties :

| Sortie | Type | Contenu |
|---|---|---|
| `model` | MODEL | Le modèle avec les context windows déjà appliquées. |
| `positive` | CONDITIONING | Un conditionnement par séquence (le bon prompt sur la bonne fenêtre). |
| `latent` | LATENT | Le latent vidéo + audio vide, à la durée finale. |
| `frames` | INT | Le nombre réel d'images de la vidéo (ex. `481` pour 20 s), à brancher sur ce qui a besoin d'un nombre d'images. |

---

## 3. Prérequis

### 3.1 ComfyUI

Une version **récente** de ComfyUI, qui embarque le support MiniMax H3 et les
context windows. Le pack utilise des nodes du cœur fournis depuis fin 2025 :

- `MiniMax H3 Context Windows` (`comfy_extras/nodes_context_windows.py`) ;
- `Model Sparse Attention` (`comfy_extras/nodes_sparse_attention.py`) ;
- `Resolution Selector`, `Model Attention Backend`.

Le pack **n'embarque pas** ces nodes : il s'appuie dessus.

Si ces nodes n'existent pas dans ta liste, mets ComfyUI à jour : le pack ne
fonctionnera pas sur une installation plus ancienne.

### 3.2 Nodes complémentaires (KJNodes)

Quatre nodes viennent de
**[ComfyUI-KJNodes](https://github.com/kijai/ComfyUI-KJNodes)** et sont utilisés
dans les workflows fournis :

- `MiniMax H3 Low VRAM Attention` — réduit le pic de VRAM ;
- `MiniMax H3 Chunk FeedForward` — réduit le pic de VRAM ;
- `Skip DiT Blocks KJ` — saute certains blocs du modèle (accélérateur) ;
- `Model Preview Override` — aperçu de génération plus grand et plus lisible.

Installe-les avec **ComfyUI Manager** (« ComfyUI-KJNodes ») ou :

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/kijai/ComfyUI-KJNodes.git
```

Les deux nodes « Low VRAM » et « Chunk FeedForward » sont présents dans les dix
workflows pour limiter la mémoire, mais chacun est **bypassable**. `Skip DiT
Blocks KJ` et `Model Preview Override` sont purement optionnels : supprime-les
ou bypass-les, la génération fonctionne sans eux (plus lente et sans aperçu).

### 3.3 Modèles

Place les fichiers dans les dossiers suivants (les noms doivent rester
identiques, les workflows les référencent tels quels) :

| Type | Dossier | Fichier | Utilisé par |
|---|---|---|---|
| Modèle principal FL2VA/T2VA | `models/diffusion_models/` | `minimax_h3_fl2va_pruned_int8_convrot.safetensors` | workflows sans références |
| Modèle principal ref2va | `models/diffusion_models/` | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` | workflows full-reference |
| Encodeur texte | `models/text_encoders/` | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | tous (type `minimax` dans `CLIPLoader`) |
| VAE vidéo | `models/vae/` | `minimax_h3_video_vae_int8_convrot.safetensors` | tous |
| VAE audio | `models/vae/` | `minimax_h3_audio_vae_fp32.safetensors` | tous |
| LoRA turbo 8 steps | `models/loras/MINIMAX H3/` | `minimax_h3_fl2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors` | workflows 8 steps |
| LoRA turbo 8 steps ref2va | `models/loras/MINIMAX H3/` | `minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors` | workflows 8 steps ref |
| LoRA 2 steps | `models/loras/MINIMAX H3/` | `minimax_pi_h3_2step_fl2va_pruned_rank_64_fp16.safetensors` | workflows 2 steps (y compris ref) |
| LoRA DMAD 4 steps | `models/loras/MINIMAX H3/` | `minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16.safetensors` | workflows DMAD (y compris ref) |
| VAE d'aperçu (optionnel) | `models/vae_approx/` | `taeh3.safetensors` | aperçu en direct |

Les workflows 20 et 25 steps n'utilisent **aucun** LoRA (le `LoraLoaderModelOnly`
est en mode bypass) : seuls le modèle principal, l'encodeur et les VAE sont
nécessaires.

> Le mode full-reference réutilise le LoRA 2 steps et le LoRA DMAD du FL2VA :
> il n'existe pas de variante ref pour ces deux accélérateurs.

---

## 4. Installation

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/Verolelb/ComfyUI-ContextWindowsEasy.git
```

Puis **redémarre ComfyUI**. Les nodes apparaissent dans
`model/patch/minimax` (clic droit → Add Node, ou double-clic dans le canvas →
chercher « MiniMax H3 Auto »).

Aucune dépendance Python n'est à installer : le pack n'utilise que ce que
ComfyUI et PyTorch fournissent déjà.

---

## 5. Premier rendu, étape par étape

1. **Ouvre un workflow** : glisse
   `workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json` dans ComfyUI
   (c'est le plus rapide à tester : LoRA turbo 8 steps).
2. **Choisis la résolution** : dans `Resolution Selector`, règle le ratio
   (16:9) et la taille (0,40 MP ≈ **864 × 480**). Le node Auto reçoit
   automatiquement `width` / `height`.
3. **Règle la durée** : dans `MiniMax H3 Auto Context`,
   `duration_seconds` = `20`.
4. **Règle les séquences** : `sequences` = `5`.
5. **Écris les prompts** : dans le champ `prompts`, colle **5 blocs**
   complets séparés par une ligne ne contenant que `---` (un exemple complet
   est déjà prérempli, remplace-le).
6. **Vérifie le preset** : `sequential_preset` doit correspondre au nombre de
   steps du sampler (`LoRA 8 steps → 6 séquentiels (équilibré)` pour ce
   workflow).
7. **Queue**. La vidéo sort dans `output/` via `Save Video`.

Le même principe vaut pour les 9 autres workflows : seule l'étape « accélérateur »
change (voir §9).

---

## 6. Les mots employés dans ce README

- **Séquence** : un plan de la vidéo finale. Une séquence = un bloc de prompt =
  une fenêtre de contexte.
- **Fenêtre de contexte** : le clip que le modèle sait générer d'un coup
  (quelques secondes). Les fenêtres se chevauchent pour que la suite « colle ».
- **Recouvrement (overlap)** : nombre d'images reprises d'une fenêtre à la
  suivante.
- **Step** : une étape de débruitage. Plus il y en a, plus c'est propre et
  lent ; les LoRA « turbo », « 2 steps » et « DMAD » servent à en faire très peu.
- **Prompt (bloc)** : le texte décrivant une séquence. MiniMax H3 attend des
  champs précis (`integrated_multimodal_description`, `overall_soundscape`,
  `non_diegetic_music`).
- **T2VA / FL2VA** : texte (et éventuellement première/dernière image) → vidéo + audio.
- **ref2va / full-reference** : mêmes entrées, plus des images, une vidéo et des
  audios de référence pour garder une identité ou un décor.

---

## 7. Les prompts : un bloc par séquence

Le champ `prompts` contient **un bloc complet par séquence**, séparés par une
ligne ne contenant **que** `---` :

```text
integrated_multimodal_description: [Shot 1] ...
overall_soundscape: ...
non_diegetic_music: ...
---
integrated_multimodal_description: [Shot 1] ...
overall_soundscape: ...
non_diegetic_music: ...
```

Règles :

- le nombre de blocs doit être **exactement** égal à `sequences` (le node
  s'arrête avec un message clair sinon) ;
- les prompts sont en **anglais** (c'est ce que le modèle comprend) ;
- pas d'horodatage absolu (`At 10.00`) : chaque bloc est un clip séparé ;
- si un cut est à l'intérieur d'un bloc : `[Shot 1]`, puis
  `[Shot 2] At 00:02.000, ...` (temps **local** au bloc) ;
- répète l'identité, les vêtements, le lieu et la lumière dans chaque bloc : les
  blocs sont encodés séparément ;
- les champs `overall_soundscape` et `non_diegetic_music` sont répétés dans
  chaque bloc ;
- la fin d'un bloc se poursuit dans le suivant grâce au recouvrement.

Le node tolère aussi des en-têtes facultatifs (`### Window 1`, `Plan 1:`,
`[Fenêtre 2]`) et les retire. Un `---` au milieu d'une phrase ne sépare rien.

### Générer les prompts avec un LLM

`prompts/SYSTEM_PROMPT_BONSAI_FR.md` est un prompt système prêt à coller dans
n'importe quel assistant : tu décris ton idée plan par plan, il renvoie les
blocs au bon format. Exemple de demande :

```text
Je veux une vidéo de 20 secondes avec 5 séquences.
Séquence 1 : une femme en robe noire est allongée sur un canapé crème.
Séquence 2 : elle se lève et marche vers la télévision.
Séquence 3 : elle allume la télé, son visage est éclairé en bleu.
Séquence 4 : elle rit aux éclats.
Séquence 5 : son rire s'arrête, elle s'effondre au sol et reste immobile.
```

Le mode d'emploi détaillé (rédaction, cadrage, pièges) est dans
`prompts/MODE_EMPLOI_FR.md`.

---

## 8. Les workflows fournis

Dix workflows prêts à l'emploi, tous basés sur le même node Auto :

| Fichier | Modèle / accélérateur | Steps |
|---|---|---|
| `MiniMax_H3_Auto_Duree_Sequences_8steps.json` | LoRA turbo 8 steps | 8 |
| `MiniMax_H3_Auto_Duree_Sequences_2steps.json` | LoRA 2 steps (`lcm`) | 2 |
| `MiniMax_H3_Auto_Duree_Sequences_DMAD4.json` | LoRA DMAD 4 steps (`lcm`) | 4 |
| `MiniMax_H3_Auto_Duree_Sequences_20steps.json` | sans LoRA | 20 |
| `MiniMax_H3_Auto_Duree_Sequences_25steps.json` | sans LoRA | 25 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_8steps.json` | ref2va turbo 8 steps | 8 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json` | ref2va LoRA 2 steps | 2 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_DMAD4.json` | ref2va DMAD 4 steps | 4 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_20steps.json` | ref2va sans LoRA | 20 |
| `MiniMax_H3_Auto_Ref_Duree_Sequences_25steps.json` | ref2va sans LoRA | 25 |

Chaque workflow contient une note `Markdown` en français qui rappelle les
réglages, directement sur le canvas.

---

## 9. Accélérateurs : 2, 4, 8, 20 ou 25 steps

| Workflow | Sampler | Steps | Shifts | Preset à choisir |
|---|---|---:|---|---|
| 2 steps | `lcm` | 2 | 12 / 2 | `LoRA 2 steps → 2 séquentiels` |
| DMAD 4 steps | `lcm` | 4 | 12 / 2 | `LoRA 4 steps → 4 séquentiels` |
| Turbo 8 steps | `res_multistep` / `simple` | 8 | — | `LoRA 8 steps → 6 séquentiels (équilibré)` |
| Sans LoRA | `res_multistep` / `simple` | 20 | — | `Sans LoRA 20 steps → 10 séquentiels (équilibré)` |
| Sans LoRA | `res_multistep` / `simple` | 25 | — | `Sans LoRA 25 steps → 12 séquentiels (équilibré)` |

Les workflows 2 steps et DMAD traversent aussi le node `ModelSamplingMiniMaxH3`
(identifiant `MiniMaxH3SigmaShift`) pour les shifts 12 / 2.

### Le preset `sequential_steps`

`sequential_steps` est le nombre de steps faits **fenêtre par fenêtre** ; les
steps restants sont faits sur toutes les fenêtres à la fois. Plus il est élevé,
plus chaque plan est cohérent avec son propre prompt, plus c'est lent.

| Ce que tu utilises | Preset | `sequential_steps` |
|---|---|---:|
| LoRA 2 steps | `LoRA 2 steps → 2 séquentiels` | 2 |
| LoRA 4 steps (DMAD) | `LoRA 4 steps → 4 séquentiels` | 4 |
| LoRA 8 steps, équilibré | `LoRA 8 steps → 6 séquentiels (équilibré)` | 6 |
| LoRA 8 steps, continuité max | `LoRA 8 steps → 8 séquentiels (max)` | 8 |
| Sans LoRA 20 steps, équilibré | `Sans LoRA 20 steps → 10 séquentiels (équilibré)` | 10 |
| Sans LoRA 20 steps, max | `Sans LoRA 20 steps → 20 séquentiels (max)` | 20 |
| Sans LoRA 25 steps, équilibré | `Sans LoRA 25 steps → 12 séquentiels (équilibré)` | 12 |
| Sans LoRA 25 steps, max | `Sans LoRA 25 steps → 25 séquentiels (max)` | 25 |
| Valeur libre | `Personnalisé` | le widget `sequential_steps` |

**Le preset doit correspondre au nombre total de steps du sampler.** Si tu
passes de 8 à 20 steps sans changer le preset, le résultat se dégrade. Pour un
séquentiel intégral, prends le preset `max` (ou `Personnalisé` avec le nombre
total de steps).

`carry_frames` reste à `5` par défaut (les images reportées d'une fenêtre à la
suivante). Monte à `22` si tu vois des sauts entre deux plans.

### Skip DiT Blocks + sparse attention

Les workflows branchent deux nodes entre le LoRA et le reste de la chaîne :

- `Skip DiT Blocks KJ` — `double_blocks` = `6-11, 13, 15`, de 0 à 1 ;
- `Model Sparse Attention` — `sol-attn`, tau 1,3, de 0,2 à 1 (0,0 en 2 steps),
  `extra_tokens` 256, `sink_conditioning` = `exact_kv_and_rows`.

Ce sont des accélérateurs expérimentaux. Pour revenir au modèle intact :
bypass les deux nodes, ou vide `double_blocks` dans `Skip DiT Blocks KJ`.

---

## 10. Images première / dernière

Le node a deux entrées optionnelles :

- `first_frame` → attachée à la **première** séquence, à l'image 0 ;
- `last_frame` → attachée à la **dernière** séquence, à la dernière image.

Pour une vidéo longue, **pas d'en-tête FL2VA global** : chaque bloc est un clip
séparé. Le premier bloc peut commencer par :

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

Le dernier bloc peut commencer par :

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the final frame of the target video.
```

Le placement réel est fait par les keyframes du node ; cette ligne guide le
modèle.

Pour un **clip unique** (une seule séquence) avec deux images, utilise l'en-tête
FL2VA officiel complet :

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.
```

Les images sont redimensionnées en cover-crop centré sur `width × height`.

---

## 11. Durées et nombres de séquences possibles

Le node refuse les combinaisons irréalistes (fenêtre trop grande pour la VRAM)
et indique dans le message d'erreur les nombres de séquences qui fonctionnent.

| Durée | Séquences acceptées |
|---:|---|
| 5 s | 1 à 3 |
| 10 s | 1 à 7 |
| 15 s | 2 à 10 |
| 20 s | **3 à 14** |
| 30 s | 4 à 14, 16 à 20 |
| 45 s | 6 à 16, 18 à 20 |
| 60 s | 8 à 14, 16 à 17, 19 à 20 |
| 90 s | 12 à 14, 16, 18, 20 |

Exemples :

- 20 s / 5 → OK ;
- 20 s / 2 → refusé, le node propose 3 à 14 ;
- 60 s / 9 → OK ;
- 60 s / 7 → refusé, le node propose 8 à 20.

---

## 12. Résolution, VRAM et aperçu

Les workflows entourent le node Auto de plusieurs nodes de confort :

| Node | Réglage | À quoi ça sert |
|---|---|---|
| `Resolution Selector` | 16:9, 0,40 MP | donne `width` / `height` (864 × 480) au node Auto |
| `Model Attention Backend` | `comfy kitchen attention` | backend d'attention rapide |
| `MiniMax H3 Low VRAM Attention` (KJNodes) | `head_chunks` 4 | baisse le pic de VRAM (résultat identique) |
| `MiniMax H3 Chunk FeedForward` (KJNodes) | `chunks` 2, `seq_threshold` 4096 | baisse le pic de VRAM (résultat identique) |
| `Model Preview Override` (KJNodes) | `preview_frames` 140, `preview_fps` 24, `tiny_vae` `taeh3.safetensors` | aperçu en direct plus grand |

Les nodes « Low VRAM » et « Chunk FeedForward » ne changent **pas** le résultat,
seulement la mémoire utilisée. Si tu manques de VRAM, monte `head_chunks` et
`chunks` ; si tu en as de reste, remets 1 pour les désactiver.

Pour produire une autre taille : change le ratio ou les MP dans
`Resolution Selector` (ex. 0,25 MP ≈ 688 × 384 pour un test rapide).

---

## 13. Mode full-reference (ref2va)

Même principe, avec des références. Le node **MiniMax H3 Auto Context Ref**
accepte en plus :

- `ref_image_1` … `ref_image_4` → `<Picture 1>` … `<Picture 4>` ;
- `ref_video` (+ `ref_video_audio`) → `<Video 1>` ;
- `ref_audio_1`, `ref_audio_2` → `<Audio N>`.

Il encode les références une seule fois, puis encode chaque bloc avec
`clip.tokenize(prompt, minimax_ref_items=...)` et attache `minimax_refs` au
conditionnement de chaque fenêtre.

Les workflows ref chargent `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
(le checkpoint ref2va, **pas** le FL2VA). Trois `LoadImage` sont branchés sur
`<Picture 1>` à `<Picture 3>` (`example.png`, `image (1).png`,
`image (2).png`) : remplace-les par tes images.

### Prompts full-reference

Six sections par bloc, dans cet ordre : `subject_definitions`, `summary`,
`retention_analysis`, `detailed_description`, `overall_soundscape`,
`non_diegetic_music`. Un bloc par séquence, séparés par `---`, et **chaque bloc
est autonome** : il est encodé séparément, donc répète les définitions dans
chaque bloc.

- guide de référence : `prompts/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` ;
- prompt système pour LLM : `prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md`.

`ref_image_size` :

- `match` (défaut) : chaque image est réduite à la surface de la génération —
  rapide ;
- `max` : bord court 2048 px, meilleure fidélité d'identité, **beaucoup plus
  lent** (les tokens de référence passent à chaque step).

Les références sont ré-encodées pour chaque séquence : 5 séquences = 5 passages
vision.

---

## 14. Comment ça marche à l'intérieur

Quand tu cliques sur Queue, le node :

1. arrondit la durée sur la grille H3 (`17k+5` images à 24 fps) ;
2. cherche un couple `context_length` / `context_overlap` qui produit
   **exactement** le nombre de fenêtres demandé ;
3. privilégie une fenêtre raisonnable (max ~10 s) et un recouvrement d'au moins
   20 % ;
4. applique `comfy.context_windows.IndexListContextHandler` au modèle, avec
   `split_conds_to_windows = true` et le sampling séquentiel ;
5. encode un prompt par séquence et le place sur la bonne fenêtre ;
6. crée le latent vidéo + audio à la durée finale ;
7. renvoie le nombre réel d'images sur la sortie `frames`.

Exemple de message console pour 20 s / 5 séquences :

```text
[MiniMax H3 Auto Context] 20.04s, 5 sequence(s) -> 5 window(s);
context_length=42 latent (141 frames, 5.88s),
context_overlap=12 latent (39 frames, 1.63s),
cond regions K=5; sequential_steps=6 (LoRA 8 steps → 6 séquentiels (équilibré)), carry_frames=5
```

Le nombre de fenêtres est exact : le node parcourt les valeurs valides de
`context_length` et `context_overlap` et ne garde que celles qui donnent le bon
nombre de fenêtres **et** un prompt distinct par fenêtre.

---

## 15. Limites réalistes

- H3 est entraîné sur ~5–15 s. Les fenêtres permettent d'aller plus loin, mais
  la dérive (visages, texture, audio) augmente avec la durée.
- **20–30 s** : confortable. **45–60 s** : possible, expérimental. Au-delà, la
  qualité et le temps explosent.
- Une fenêtre plus grande coûte plus de VRAM. Pour 60 s, préfère beaucoup de
  séquences (8 à 20) plutôt que 5 grosses fenêtres.
- Le sampling séquentiel traite chaque fenêtre séparément : 14 fenêtres coûtent
  beaucoup plus qu'un clip de 5 s.

---

## 16. Dépannage

| Message / symptôme | Cause | Solution |
|---|---|---|
| `3 prompt block(s) for 5 sequence(s)` | le nombre de blocs `---` ne correspond pas à `sequences` | ajoute ou enlève un bloc |
| `Cannot fit 2 sequence(s) into 20.04s…` | combinaison impossible avec une fenêtre sûre | choisis un nombre dans la plage indiquée (§11) |
| Le node `MiniMax H3 Auto Context` n'existe pas | pack non installé ou ComfyUI non redémarré | vérifie le dossier `custom_nodes` puis redémarre |
| `MiniMax H3 Context Windows` / `Model Sparse Attention` manquants en rouge | ComfyUI trop ancien | mets ComfyUI à jour |
| `Skip DiT Blocks KJ` / `Model Preview Override` en rouge | KJNodes absent | installe `ComfyUI-KJNodes`, ou supprime/bypass ces nodes |
| Modèle introuvable au chargement | fichier mal placé ou renommé | respecte les dossiers et noms du §3.3 |
| VRAM saturée (`out of memory`) | fenêtre trop grande ou résolution trop haute | baisse les MP, augmente `sequences`, monte `head_chunks` / `chunks` |
| Sauts visibles entre deux plans | recouvrement insuffisant | passe `carry_frames` à `22` |
| Vidéo incohérente avec les prompts | preset `sequential_steps` inadapté au nombre de steps | §9 |

---

## 17. Contenu du dépôt

```text
__init__.py            enregistrement des nodes
nodes.py               les trois nodes et le calcul des fenêtres
README.md              ce fichier
README.en.md           version anglaise
prompts/
  MODE_EMPLOI_FR.md                    mode d'emploi détaillé
  SYSTEM_PROMPT_BONSAI_FR.md           prompt système LLM (T2VA / FL2VA)
  SYSTEM_PROMPT_BONSAI_REF_FR.md       prompt système LLM (full-reference)
  SYSTEM_PROMPT_FL2VA_WINDOWS.md       prompt système (montage manuel par fenêtre)
  VIDEO_PROMPT_WRITING_GUIDE_ref_en.md guide officiel des prompts full-reference
workflows/             les 10 workflows décrits au §8
```

## 18. Montage manuel (optionnel)

`MiniMax H3 Window Prompts` + le node cœur `MiniMax H3 Context Windows`
permettent de monter la même chose à la main, en choisissant soi-même
`context_length` / `context_overlap`. Dans ce cas :

- les deux nodes doivent avoir **les mêmes** valeurs de contexte ;
- `split_conds_to_windows = true` ;
- avec `124` / `39`, 20 s donne 6 fenêtres : il faut donc 6 blocs ;
- le prompt système complet est `prompts/SYSTEM_PROMPT_FL2VA_WINDOWS.md`.

C'est utile pour expérimenter, mais ce n'est plus nécessaire pour l'usage
normal.
