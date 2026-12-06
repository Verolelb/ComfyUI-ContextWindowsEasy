# MiniMax H3 — vidéo longue simple (durée + séquences)

Node et workflows ComfyUI pour faire des vidéos MiniMax H3 plus longues que
les ~15 s natives **sans calculer de contexte**.

Tu choisis :

- une **durée** (ex. 20 s) ;
- un **nombre de séquences** (ex. 5) ;
- **un bloc de prompt par séquence**.

Le mode **full-reference** (`ref2va`) est fourni de la même façon : voir
« Mode full-reference » plus bas.

Le node `MiniMax H3 Auto Context` choisit tout seul `context_length` et
`context_overlap`, applique les context windows au modèle et associe chaque
prompt à sa fenêtre. Pour 20 s / 5 séquences, il trouve par exemple une fenêtre
de 5,88 s avec 1,63 s de recouvrement.

## Démarrage rapide

1. Ce dossier doit être dans `ComfyUI/custom_nodes/` (c'est déjà le cas ici).
2. Redémarre ComfyUI.
3. Charge `workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json` (drag & drop).
4. Dans le node **Auto : durée + séquences**, mets :
   - `duration_seconds` = `20` ;
   - `sequences` = `5` ;
   - `prompts` = 5 blocs complets, séparés par une ligne `---`.
5. Génère.

Le preset par défaut est `LoRA 8 steps → 6 séquentiels (équilibré)`. Pour DMAD,
choisis `LoRA 4 steps → 4 séquentiels`.

C'est tout. Tu ne touches ni à `context_length`, ni à `context_overlap`, ni au
node core `MiniMax H3 Context Windows`.

Workflows fournis :

| Workflow | Usage |
|---|---|
| `workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json` | turbo 8 steps (LoRA actif) |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_2steps.json` | LoRA 2 steps |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_DMAD4.json` | DMAD 4 steps |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_20steps.json` | sans LoRA, 20 steps (LoRA bypassé) |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_25steps.json` | sans LoRA, 25 steps (LoRA bypassé) |

## Ce que fait le node

Le node :

1. arrondit la durée sur la grille H3 (`17k+5` images à 24 fps) ;
2. cherche un couple `context_length` / `context_overlap` qui produit
   **exactement** le nombre de fenêtres demandé ;
3. privilégie une fenêtre raisonnable (maximum ~10 s) et un recouvrement
   d'au moins 20 % ;
4. applique `comfy.context_windows.IndexListContextHandler` au modèle, avec
   `split_conds_to_windows = true` et le sampling séquentiel ;
5. encode un prompt par séquence et le place sur la bonne fenêtre ;
6. crée le latent vidéo + audio à la durée finale ;
7. renvoie le nombre réel d'images de la vidéo sur la sortie `frames` (INT),
   par exemple `481` pour 20 s.

Console pour 20 s / 5 séquences :

```text
[MiniMax H3 Auto Context] 20.04s, 5 sequence(s) -> 5 window(s);
context_length=42 latent (141 frames, 5.88s),
context_overlap=12 latent (39 frames, 1.63s),
cond regions K=5; sequential_steps=6 (LoRA 8 steps → 6 séquentiels (équilibré)), carry_frames=5
```

### Pourquoi le nombre de fenêtres est exact

Le node parcourt les valeurs valides de `context_length` et `context_overlap`
et ne garde que celles qui donnent le bon nombre de fenêtres. Il vérifie aussi
que chaque fenêtre peut recevoir un prompt distinct. Quand les régions
naturelles se chevauchent, il ajoute des entrées de remplissage pour que chaque
fenêtre ait bien son propre prompt.

### Combinaisons possibles

Le node refuse les combinaisons irréalistes au lieu de produire une vidéo
dégradée. Il indique alors les nombres de séquences possibles.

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

## Les prompts

Un bloc par séquence, séparés par une ligne ne contenant **que** `---` :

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

- le nombre de blocs doit être **exactement** égal à `sequences` ;
- les 3 champs sont en anglais ;
- pas de timestamp absolu (`At 10.00`) : chaque bloc est un clip séparé ;
- si un cut est dans un bloc : `[Shot 1]`, puis
  `[Shot 2] At 00:02.000, ...` (temps local) ;
- répète l'identité, les vêtements, le lieu et la lumière dans chaque bloc ;
- la fin d'un bloc se poursuit dans le suivant : le node ajoute un recouvrement ;
- `overall_soundscape` et `non_diegetic_music` sont répétés dans chaque bloc.

Le node accepte aussi des en-têtes facultatifs (`### Window 1`, `Plan 1:`,
`[Fenêtre 2]`), qu'il retire. Un `---` au milieu d'une phrase ne sépare pas.

### Avec Bonsai

Copie `prompts/SYSTEM_PROMPT_BONSAI_FR.md` dans le system prompt de Bonsai,
puis envoie par exemple :

```text
Je veux une vidéo de 20 secondes avec 5 séquences.
Séquence 1 : une femme en robe noire est allongée sur un canapé crème.
Séquence 2 : elle se lève et marche vers la télévision.
Séquence 3 : elle allume la télé, son visage est éclairé en bleu.
Séquence 4 : elle rit aux éclats.
Séquence 5 : son rire s'arrête, elle s'effondre au sol et reste immobile.
```

Bonsai renvoie **5 blocs**, un par séquence. Colle-les dans le node avec
`duration_seconds = 20` et `sequences = 5`. Il n'a aucun calcul de fenêtres à
faire : le node s'en occupe.

Le mode d'emploi détaillé est dans `prompts/MODE_EMPLOI_FR.md`.

## Images première / dernière

Le node a deux entrées optionnelles :

- `first_frame` → attachée au premier bloc, à l'image 0 ;
- `last_frame` → attachée au dernier bloc, à la dernière image.

Pour une vidéo longue, **pas d'en-tête FL2VA global** : chaque bloc est un clip
séparé. Le premier bloc peut commencer par :

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

Le dernier bloc peut commencer par :

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the final frame of the target video.
```

Le placement réel est fait par les keyframes du node ; la ligne guide le modèle.

Pour un **clip unique** (un seul bloc) avec deux images, utilise l'en-tête
officiel FL2VA complet :

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot N) aligns with the S.SS-second mark of the target video.
```

L'image est redimensionnée en cover-crop centré sur `width × height`.

## Préréglages de sequential_steps

Le node Auto a un menu `sequential_preset` qui règle `sequential_steps` pour toi.
`sequential_steps` est le nombre de steps faits **fenêtre par fenêtre** ; les
steps restants sont faits jointement sur toutes les fenêtres.

| Ce que tu utilises | Preset | `sequential_steps` |
|---|---|---:|
| LoRA 2 steps | `LoRA 2 steps → 2 séquentiels` | 2 |
| LoRA 4 steps (DMAD) | `LoRA 4 steps → 4 séquentiels` | 4 |
| LoRA 8 steps, équilibré | `LoRA 8 steps → 6 séquentiels (équilibré)` | 6 |
| LoRA 8 steps, max continuité | `LoRA 8 steps → 8 séquentiels (max)` | 8 |
| Sans LoRA, 20 steps, équilibré | `Sans LoRA 20 steps → 10 séquentiels (équilibré)` | 10 |
| Sans LoRA, 20 steps, max | `Sans LoRA 20 steps → 20 séquentiels (max)` | 20 |
| Sans LoRA, 25 steps, équilibré | `Sans LoRA 25 steps → 12 séquentiels (équilibré)` | 12 |
| Sans LoRA, 25 steps, max | `Sans LoRA 25 steps → 25 séquentiels (max)` | 25 |
| Valeur libre | `Personnalisé` | le widget `sequential_steps` |

Le preset doit correspondre au nombre total de steps du sampler. Si tu passes
de 8 à 20 steps sans changer le preset, le résultat sera mauvais. Pour tout
séquentiel, prends le preset `max` ou `Personnalisé` avec le nombre total de
steps.

`carry_frames` reste à `5` par défaut. Monte à `22` si tu vois des sauts.

## Mode full-reference (ref2va)

Même principe, mais avec des références. Le node `MiniMax H3 Auto Context Ref`
accepte `duration_seconds`, `sequences`, les blocs de prompt full-reference et :

- `ref_image_1` … `ref_image_4` → `<Picture 1>` … `<Picture 4>` ;
- `ref_video` (+ `ref_video_audio`) → `<Video 1>` ;
- `ref_audio_1`, `ref_audio_2` → `<Audio N>`.

Il encode les références une seule fois, puis encode chaque bloc avec
`clip.tokenize(prompt, minimax_ref_items=...)` et attache `minimax_refs` au
conditionnement de chaque fenêtre. Sorties : `model`, `positive`, `latent`,
`frames` (INT).

| Workflow | Usage |
|---|---|
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_8steps.json` | ref2va turbo 8 steps |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json` | ref2va LoRA 2 steps |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_DMAD4.json` | ref2va DMAD 4 steps |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_20steps.json` | ref2va sans LoRA, 20 steps |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_25steps.json` | ref2va sans LoRA, 25 steps |

Tous les workflows ref chargent `minimax_h3_ref2va_pruned_int8_convrot.safetensors`
(le checkpoint ref2va, pas le FL2VA).

Les trois `LoadImage` des workflows sont branchés sur `<Picture 1>` à
`<Picture 3>` (`example.png`, `image (1).png`, `image (2).png` par défaut) :
remplace-les par tes images.

### Prompts full-reference

Six sections par bloc, dans cet ordre : `subject_definitions`, `summary`,
`retention_analysis`, `detailed_description`, `overall_soundscape`,
`non_diegetic_music`. Un bloc par séquence, séparés par `---`, et **chaque
bloc est autonome** : il est encodé séparément, donc répète les définitions
dans chaque bloc.

- guide de référence : `prompts/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` ;
- prompt système Bonsai : `prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md`.

`ref_image_size` : `match` (rapide) ou `max` (bord court 2048 px, meilleure
identité, beaucoup plus lent : les tokens de référence passent à chaque step).
Les références sont ré-encodées pour chaque séquence, donc 5 séquences =
5 passages vision.

## Turbo et DMAD

| Accélérateur | Réglages |
|---|---|
| LoRA 2 steps | `MINIMAX H3/minimax_pi_h3_2step_fl2va_pruned_rank_64_fp16`, sampler `lcm`, 2 steps, shifts 12/2, preset `LoRA 2 steps → 2 séquentiels`, plus `Skip DiT Blocks KJ` (`6-11, 13, 15`) → `Model Sparse Attention` (`sol-attn`, tau 1.3) |
| Turbo 8 steps | `MINIMAX H3/minimax_h3_fl2v_turbo_8step_v1.1_768p_comfyui_bf16` (ref : `MINIMAX H3/minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16`), 8 steps, preset `LoRA 8 steps → 6 séquentiels (équilibré)` |
| DMAD 4 steps | `MINIMAX H3/minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16`, sampler `lcm`, 4 steps, shifts 12/2, preset `LoRA 4 steps → 4 séquentiels` |
| Sans LoRA 20 | `workflows/MiniMax_H3_Auto_Duree_Sequences_20steps.json` (LoRA bypassé), 20 steps, preset `Sans LoRA 20 steps → 10 séquentiels (équilibré)` |
| Sans LoRA 25 | `workflows/MiniMax_H3_Auto_Duree_Sequences_25steps.json` (LoRA bypassé), 25 steps, preset `Sans LoRA 25 steps → 12 séquentiels (équilibré)` |

Chaque workflow charge aussi deux nodes sur la chaîne modèle, entre le LoRA et
le reste : `Skip DiT Blocks KJ` (`double_blocks` = `6-11, 13, 15`, 0 → 1) puis
`Model Sparse Attention` (`sol-attn`, tau 1.3, 0.2 → 1, `extra_tokens` 256,
`sink_conditioning` = `exact_kv_and_rows` ; en 2 steps la plage commence à 0.00.
Retire-les ou vide `double_blocks` si tu veux revenir au modèle intact.

## Résolution, aperçu et VRAM

Les workflows branchent quatre nodes autour du node Auto :

- `ResolutionSelector` → `width` / `height` du node Auto (16:9, 0,40 MP
  donnent 864 × 480 ; change le ratio ou les MP pour une autre taille) ;
- `Model Attention Backend` : `comfy kitchen attention` ;
- `MiniMax H3 Low VRAM Attention` : `head_chunks` 4 ;
- `MiniMax H3 Chunk FeedForward` : `chunks` 2, `seq_threshold` 4096 ;
- `Model Preview Override` (KJNodes) : aperçu en direct plus grand,
  `preview_frames` 140, `preview_fps` 24, VAE vidéo branché sur `vae`, VAE
  audio sur `audio_vae`, `tiny_vae` = `taeh3.safetensors`.

Les trois nodes VRAM ne changent pas le résultat, seulement la VRAM de pointe.
Si tu es limité, monte `head_chunks` et `chunks` ; si tu as de la marge, remets
1 pour désactiver.

## Montage manuel (sans workflow fourni)

Les deux workflows `MiniMax_H3_Long_Video_Par_Fenetre*` ont été supprimés.
Le node `MiniMax H3 Window Prompts` et le node core `MiniMax H3 Context
Windows` restent disponibles si tu veux monter ça à la main.

Dans ce cas :

- `MiniMax H3 Window Prompts` encode les blocs ;
- `MiniMax H3 Context Windows` applique les fenêtres ;
- les deux nodes doivent avoir les mêmes `context_length` / `context_overlap` ;
- `split_conds_to_windows = true` ;
- le system prompt complet est `prompts/SYSTEM_PROMPT_FL2VA_WINDOWS.md` ;
- avec 124/39, 20 s donne 6 fenêtres : il faut 6 blocs.

C'est utile pour expérimenter, mais ce n'est plus nécessaire pour l'usage
normal.

## Limites réalistes

- H3 est entraîné sur ~5–15 s. Les fenêtres permettent d'aller plus loin, mais
  la dérive (visages, texture, audio) augmente avec la durée.
- **20–30 s** : confortable. **45–60 s** : possible, expérimental. Au-delà, la
  qualité et le temps explosent.
- Une fenêtre de contexte plus grande coûte plus de VRAM. Pour 60 s, utilise
  beaucoup de séquences (8 à 20) plutôt que 5 grosses fenêtres.
- Si la VRAM sature : baisse `width`/`height`, augmente le nombre de séquences,
  ou passe au checkpoint `pruned_w6a8`.
- Le sampling séquentiel traite chaque fenêtre séparément : 14 fenêtres coûtent
  beaucoup plus qu'un clip de 5 s.

## Fichiers

```text
__init__.py
nodes.py
README.md
prompts/SYSTEM_PROMPT_BONSAI_FR.md
prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md
prompts/SYSTEM_PROMPT_FL2VA_WINDOWS.md
prompts/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md
prompts/MODE_EMPLOI_FR.md
workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json
workflows/MiniMax_H3_Auto_Duree_Sequences_2steps.json
workflows/MiniMax_H3_Auto_Duree_Sequences_DMAD4.json
workflows/MiniMax_H3_Auto_Duree_Sequences_20steps.json
workflows/MiniMax_H3_Auto_Duree_Sequences_25steps.json
workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_8steps.json
workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json
workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_DMAD4.json
workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_20steps.json
workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_25steps.json
```

## Vérifications

Validé ici :

- syntaxe Python ;
- recherche automatique pour 20 s / 5 → `C=42`, `O=12`, 5 fenêtres ;
- 20 s / 4 → `C=47`, `O=12`, 4 fenêtres ;
- 60 s / 9 → `C=67`, `O=17`, 9 fenêtres avec 1 prompt par fenêtre ;
- refus de 20 s / 2 avec la liste des séquences possibles ;
- erreur si le nombre de blocs ne correspond pas au nombre de séquences ;
- préréglages `sequential_steps` 2 / 4 / 6 / 8 / 10 / 12 / 20 / 25 vérifiés ;
- liens JSON des quatre workflows T2VA, y compris `ResolutionSelector` →
  `width` / `height`, la chaîne attention / low VRAM / chunk FF → aperçu →
  sampler, et la sortie `frames` ;
- comptage des widgets de chaque node des workflows comparé aux schémas
  installés (ComfyUI core, KJNodes) ;
- node Ref simulé : 20 s / 5 séquences → 481 images, 5 conditionnements,
  5 appels `clip.tokenize` avec les items `image`/`audio`/`video` dans l'ordre
  du node core, `minimax_refs` sur chaque conditionnement, vidéo + audio de
  référence → blocs `image`, `video_audio`, `audio` ;
- 10 workflows (5 T2VA + 5 ref) validés : liens, **entrées obligatoires toutes
  branchées**, accessibilité de chaque node depuis `SaveVideo`, et existence
  locale de chaque modèle / LoRA / image référencé ;

**Pas exécuté dans ComfyUI avec les modèles** : le rendu réel et la VRAM
restent à confirmer sur ton installation.
