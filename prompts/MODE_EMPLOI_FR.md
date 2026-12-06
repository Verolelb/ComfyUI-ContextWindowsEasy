# Mode d'emploi — MiniMax H3 Auto Context

## 1. Choisir le bon workflow

| Workflow | Pour qui | Réglages |
|---|---|---|
| `workflows/MiniMax_H3_Auto_Duree_Sequences_8steps.json` | **Le plus simple** (turbo 8 steps) | durée + nombre de séquences + prompts |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_2steps.json` | LoRA 2 steps | 2 steps, shifts 12/2, preset 2 séquentiels |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_DMAD4.json` | Version DMAD 4 steps | idem, LoRA DMAD |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_20steps.json` | Sans LoRA, 20 steps | LoRA bypassé, 20 steps |
| `workflows/MiniMax_H3_Auto_Duree_Sequences_25steps.json` | Sans LoRA, 25 steps | LoRA bypassé, 25 steps |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_8steps.json` | **Ref** (ref2va), turbo 8 steps | durée + séquences + références |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json` | Ref, LoRA 2 steps | 2 steps, shifts 12/2, preset 2 séquentiels |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_DMAD4.json` | Ref, DMAD 4 steps | idem, LoRA DMAD |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_20steps.json` | Ref, sans LoRA, 20 steps | LoRA bypassé |
| `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_25steps.json` | Ref, sans LoRA, 25 steps | LoRA bypassé |

Pour le quotidien, prends le premier. Tu n'as **aucun calcul de contexte** à faire.

## 2. Utilisation du node Auto

Dans `MiniMax H3 Auto Context`, tu ne règles que :

- `duration_seconds` : la durée finale, par exemple `20` ;
- `sequences` : le nombre de séquences, par exemple `5` ;
- `prompts` : **un bloc complet par séquence** ;
- `sequential_preset` : le préréglage correspondant à ton LoRA / nombre de steps ;
- éventuellement `first_frame` et `last_frame`.

Le node calcule automatiquement :

- `context_length` et `context_overlap` ;
- le nombre de fenêtres, qui sera **exactement** égal à `sequences` ;
- l'association entre chaque bloc de prompt et sa fenêtre ;
- l'application des context windows au modèle ;
- le nombre réel d'images de la vidéo, sur la sortie `frames` (INT)
  (ex. `481` pour 20 s).

### Exemple : 20 s / 5 séquences

Le node choisit :

```text
context_length = 42 latent  (141 images, 5,88 s)
context_overlap = 12 latent (39 images, 1,63 s)
5 fenêtres
```

La console affiche :

```text
[MiniMax H3 Auto Context] 20.04s, 5 sequence(s) -> 5 window(s);
context_length=42 latent (141 frames, 5.88s),
context_overlap=12 latent (39 frames, 1.63s),
cond regions K=5; sequential_steps=6 (LoRA 8 steps → 6 séquentiels (équilibré)), carry_frames=5
```

Tu n'as rien d'autre à recopier : le node applique lui-même le handler de contexte.

## 3. Les prompts : un bloc par séquence

Le contrat est volontairement simple :

- `S` séquences → exactement `S` blocs ;
- blocs séparés par une ligne ne contenant que `---` ;
- chaque bloc contient les 3 champs officiels :

```text
integrated_multimodal_description: ...
overall_soundscape: ...
non_diegetic_music: ...
```

Le node **refuse** un nombre de blocs différent du nombre de séquences, avec un message clair. Ce n'est pas un avertissement silencieux.

### Avec Bonsai

1. Copie tout `prompts/SYSTEM_PROMPT_BONSAI_FR.md` dans le system prompt de Bonsai.
2. Envoie par exemple :

```text
Je veux une vidéo de 20 secondes avec 5 séquences.
Séquence 1 : une femme en robe noire est allongée sur un canapé crème.
Séquence 2 : elle se lève et marche vers la télévision.
Séquence 3 : elle allume la télé, son visage est éclairé en bleu.
Séquence 4 : elle rit aux éclats.
Séquence 5 : son rire s'arrête, elle s'effondre au sol et reste immobile.
```

3. Bonsai renvoie **5 blocs**, un par séquence.
4. Colle ces 5 blocs dans `prompts`, mets `duration_seconds = 20` et `sequences = 5`.
5. Génère.

Bonsai n'a pas à connaître les fenêtres, les latents ou les recouvrements : le node s'en charge.

## 4. Quelles combinaisons sont possibles ?

Le node limite la taille d'une fenêtre de contexte pour éviter d'exploser la VRAM. Toutes les combinaisons ne sont donc pas possibles. Voici les nombres de séquences acceptés pour les durées courantes :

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

Pour une vidéo longue, il faut donc **beaucoup de séquences** : 60 s avec 5 séquences demanderait une fenêtre énorme. Le node refuse et indique les valeurs possibles.

Exemples :

- 20 s / 5 → OK ;
- 20 s / 2 → refusé (le node propose 3 à 14) ;
- 60 s / 9 → OK ;
- 60 s / 7 → refusé (le node propose 8 à 20).

## 5. Images première / dernière

- `first_frame` : le node l'attache au premier bloc, à l'image 0.
- `last_frame` : le node l'attache au dernier bloc, à la dernière image de la vidéo.
- Pour une vidéo longue, **pas d'en-tête FL2VA global** : chaque bloc est un clip séparé.
- Le premier bloc peut commencer par la ligne I2VA :

```text
For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
```

- Le dernier bloc peut commencer par la ligne L2VA :

```text
How the reference pictures align with the target video — <Picture 1> (from [Shot N]) aligns with the final frame of the target video.
```

Le placement réel est fait par les keyframes du node ; la ligne guide le modèle.

## 6. Préréglages de sequential_steps

Le menu `sequential_preset` règle `sequential_steps` à ta place.
`sequential_steps` = nombre de steps faits **fenêtre par fenêtre** ; les steps
restants sont faits jointement sur toutes les fenêtres.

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

Règles :

- le preset doit correspondre au **nombre total de steps du sampler** ;
- LoRA 2 steps : `2` fait tout en séquentiel, il n'y a pas de compromis ;
- LoRA 8 steps : `6` est le compromis continuité / vitesse, `8` fait tout en
  séquentiel ;
- sans LoRA 20 steps : `10` est le compromis, `20` fait tout en séquentiel ;
- sans LoRA 25 steps : `12` est le compromis, `25` fait tout en séquentiel ;
- `Personnalisé` utilise la valeur numérique du widget `sequential_steps`.

### Sans LoRA

- `workflows/MiniMax_H3_Auto_Duree_Sequences_20steps.json` : LoRA bypassé
  (`Ctrl+B` pour le réactiver), 20 steps, preset
  `Sans LoRA 20 steps → 10 séquentiels (équilibré)` ;
- `workflows/MiniMax_H3_Auto_Duree_Sequences_25steps.json` : idem à 25 steps,
  preset `Sans LoRA 25 steps → 12 séquentiels (équilibré)`.

### LoRA 2 steps

- `workflows/MiniMax_H3_Auto_Duree_Sequences_2steps.json` (FL2VA) et
  `workflows/MiniMax_H3_Auto_Ref_Duree_Sequences_2steps.json` (ref2va) ;
- LoRA `MINIMAX H3/minimax_pi_h3_2step_fl2va_pruned_rank_64_fp16` ;
- sampler `lcm`, `BasicScheduler` 2 steps, `Shifts` 12 / 2 ;
- preset `LoRA 2 steps → 2 séquentiels` ;
- deux nodes sur la chaîne modèle, entre le LoRA et `Shifts` :
  `Skip DiT Blocks KJ` (`double_blocks` = `6-11, 13, 15`, 0 → 1) puis
  `Model Sparse Attention` (`sol-attn`, tau 1.3, 0 → 1, `extra_tokens` 256,
  `sink_conditioning` = `exact_kv_and_rows`).

Il n'existe pas de LoRA ref2va 2 steps dans `models/loras/MINIMAX H3` : le
workflow ref charge donc le LoRA 2 steps FL2VA sur le checkpoint ref2va. Si
le rendu casse, remplace-le par
`minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16`, passe à 8 steps et au
preset `LoRA 8 steps → 6 séquentiels (équilibré)`.

Tous les workflows (2, 4, 8, 20 et 25 steps, FL2VA et ref) ont en plus deux
nodes sur la chaîne modèle, entre le LoRA et le reste : `Skip DiT Blocks KJ`
(`double_blocks` = `6-11, 13, 15`, 0 → 1) puis `Model Sparse Attention`
(`sol-attn`, tau 1.3, 0.2 → 1, `extra_tokens` 256, `sink_conditioning` =
`exact_kv_and_rows`) ; en 2 steps la plage commence à 0.00. Désactive-les ou
vide `double_blocks` pour revenir au modèle intact.

### Turbo 8 steps

- LoRA `MINIMAX H3/minimax_h3_fl2v_turbo_8step_v1.1_768p_comfyui_bf16` (ref :
  `MINIMAX H3/minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16`) ;
- `BasicScheduler` : 8 steps ;
- preset : `LoRA 8 steps → 6 séquentiels (équilibré)`.

### DMAD 4 steps

- LoRA `MINIMAX H3/minimax_h3_DMAD_4step_full_lora_avg_rank_39_bf16` ;
- sampler `lcm`, scheduler `simple`, **4 steps** ;
- `MiniMaxH3SigmaShift` : 12 / 2 ;
- preset : `LoRA 4 steps → 4 séquentiels`.

Ne lance pas le workflow DMAD à 6 steps : le LoRA est distillé pour 4.

## 7. Montage manuel (sans workflow fourni)

Les workflows `MiniMax_H3_Long_Video_Par_Fenetre*` ont été supprimés. Les nodes
restent là si tu veux refaire le montage à la main :

Dans ce cas :

- le node `MiniMax H3 Window Prompts` produit les conditionnements ;
- le node core `MiniMax H3 Context Windows` applique les fenêtres ;
- les deux doivent avoir les **mêmes** `context_length` / `context_overlap` ;
- le system prompt complet est `prompts/SYSTEM_PROMPT_FL2VA_WINDOWS.md` ;
- le nombre de blocs doit correspondre au nombre de fenêtres (6 pour 20 s avec 124/39).

C'est utile pour expérimenter, mais ce n'est plus nécessaire pour l'usage
normal. Le même barème s'applique au widget `sequential_steps` du node core :
4 pour un LoRA 4 steps, 6 à 8 pour un LoRA 8 steps, 10 pour 20 steps,
12 pour 25 steps.

## 8. Résolution, aperçu et VRAM

Les workflows branchent aussi :

- `ResolutionSelector` → `width` / `height` du node Auto (16:9, 0,40 MP =
  864 × 480) ;
- `Model Attention Backend` : `comfy kitchen attention` ;
- `MiniMax H3 Low VRAM Attention` : `head_chunks` 4 ;
- `MiniMax H3 Chunk FeedForward` : `chunks` 2, `seq_threshold` 4096 ;
- `Model Preview Override` (KJNodes) : aperçu en direct plus grand, 140 images
  à 24 fps, VAE vidéo sur `vae`, VAE audio sur `audio_vae` et
  `tiny_vae` = `taeh3.safetensors`.

Les trois nodes VRAM ne changent pas le résultat, seulement la VRAM de pointe.
Monte `head_chunks` / `chunks` si la VRAM sature, remets 1 pour les désactiver.

## 9. Mode réf (full-reference / ref2va)

Le node `MiniMax H3 Auto Context Ref` fonctionne comme le node Auto, mais avec
des références. Tu règles toujours `duration_seconds`, `sequences` et
`prompts`, plus :

- `ref_image_1` … `ref_image_4` → `<Picture 1>` … `<Picture 4>` ;
- `ref_video` (+ `ref_video_audio`) → `<Video 1>` et son `<Audio N>` ;
- `ref_audio_1`, `ref_audio_2` → `<Audio N>` ;
- `ref_image_size` : `match` (rapide) ou `max` (bord court 2048 px, meilleure
  identité, beaucoup plus lent).

Il encode les références une fois, encode chaque bloc avec les items de
référence et attache `minimax_refs` à chaque fenêtre. Il sort aussi `frames`
(INT).

### Prompts

Un bloc complet par séquence, séparés par `---`, avec les six sections du
guide, dans cet ordre : `subject_definitions`, `summary`,
`retention_analysis`, `detailed_description`, `overall_soundscape`,
`non_diegetic_music`.

- guide : `prompts/VIDEO_PROMPT_WRITING_GUIDE_ref_en.md` ;
- prompt système Bonsai : `prompts/SYSTEM_PROMPT_BONSAI_REF_FR.md`.

Chaque bloc est encodé séparément : répète `subject_definitions` et garde les
mêmes numéros de labels dans tous les blocs. Pas de timestamp absolu, chaque
bloc est un clip séparé.

### Références dans les workflows

Les trois `LoadImage` sont branchés sur `<Picture 1>` à `<Picture 3>`
(`example.png`, `image (1).png`, `image (2).png` par défaut). Remplace les
images ; `ref_image_size` reste sur `match` au début.

Les références sont ré-encodées pour chaque séquence : 5 séquences = 5
passages vision. Commence par 20 s / 5 séquences.

## 10. Erreurs fréquentes

| Erreur | Correction |
|---|---|
| 4 blocs pour 5 séquences | Le node exige 5 blocs. Ajoute le bloc manquant. |
| `---` au milieu d'une phrase | Le séparateur doit être une ligne entière. |
| Timestamp absolu (`At 10.00`) | Chaque bloc est un clip séparé : reste en temps local. |
| En-tête FL2VA dans chaque bloc | Un seul en-tête, uniquement pour un clip unique. |
| 2 séquences pour 20 s | Refusé : utilise 3 à 14 séquences. |
| 5 séquences pour 60 s | Refusé : utilise 8 à 20 séquences. |
| VRAM saturée | Baisse `width`/`height`, ou augmente le nombre de séquences. |
| Preset incohérent avec le sampler | Choisis le preset qui correspond au nombre total de steps. |

## 11. Vérification rapide

- Le node affiche `N sequence(s) -> N window(s)` : c'est bon.
- Le nombre de blocs est égal au nombre de séquences.
- Les 3 champs sont en anglais.
- Les images sont branchées sur `first_frame` / `last_frame`, pas dans le texte des blocs du milieu.
