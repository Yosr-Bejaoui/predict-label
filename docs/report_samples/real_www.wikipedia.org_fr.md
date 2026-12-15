# Rapport d'audit d'accessibilité numérique

## 1. Aperçu
URL du site : https://www.wikipedia.org
Date de l'analyse : 2026-11-20T19:46:33.547473+00:00
Nombre de pages analysées : 2
Ce rapport présente les résultats d'une analyse automatisée de l'accessibilité du site et ne remplace pas un audit manuel complet.

## 2. Résumé analytique
L'analyse automatisée effectuée sur le site a mis en évidence plusieurs points d'attention et des non-conformités avérées qu'il convient de corriger. Les principaux problèmes identifiés concernent le contraste des couleurs, l'étiquetage des éléments de formulaire et les noms, rôles ou valeurs des composants interactifs. De plus, plusieurs éléments nécessitent une vérification humaine pour lever les incertitudes relevées par les outils de scan. La résolution des échecs de niveau A et AA doit constituer la priorité pour améliorer l'accessibilité globale.

## 3. Résultats en un coup d'œil
| Statut | Nombre |
| :--- | :--- |
| Conforme (pass) | 7 |
| Non conforme (fail) | 3 |
| À revoir (needs-review) | 5 |
| Non applicable (not-applicable) | 8 |
| Non vérifié (not-checked) | 27 |

Ces décomptes couvrent exclusivement les règles requises pour les niveaux A et AA.

## 4. Échecs critiques (Niveau A)
- Critère WCAG 3.3.2 - Étiquettes ou instructions (Labels or Instructions)
  - Preuve : `lighthouse: [https://www.wikipedia.org] label: Form elements do not have associated labels; 1 item(s)`
  - Confiance : 70 %
  - Correction pratique : Associer explicitement un libellé (via une balise `<label>` avec un attribut `for` correspondant à l'attribut `id` du champ, ou via `aria-label` / `aria-labelledby`) à chaque élément de formulaire concerné.
- Critère WCAG 4.1.2 - Nom, rôle et valeur (Name, Role, Value)
  - Preuve : `lighthouse: [https://www.wikipedia.org] label: Form elements do not have associated labels; 1 item(s) | wave: [https://www.wikipedia.org] button_empty: 1 instance(s). Empty button`
  - Confiance : 90 %
  - Correction pratique : S'assurer que tous les boutons disposent d'un texte accessible non vide (en ajoutant du texte visible à l'intérieur du bouton ou en utilisant un attribut `aria-label`) et que les champs de formulaire disposent d'un étiquetage correct.

## 5. Échecs (Niveau AA)
- Critère WCAG 1.4.3 - Contraste (minimum) (Contrast (Minimum))
  - Preuve : `wave: [https://www.wikipedia.org] contrast: 3 instance(s). Very low contrast`
  - Confiance : 70 %
  - Correction pratique : Modifier les couleurs du texte ou de l'arrière-plan des 3 instances signalées afin d'atteindre le ratio de contraste minimal requis (4.5:1 pour le texte normal).

## 6. Éléments nécessitant une révision humaine
- Critère WCAG 1.1.1 - Contenu non textuel (Non-text Content)
  - Preuve : `No violation found by axe-core, lighthouse. This rule also needs a judgment check that was not run.`
  - Confiance : 40 %
  - Pourquoi les outils sont incertains : Les outils automatisés n'ont pas détecté de violation technique, mais un jugement humain est indispensable pour s'assurer que les alternatives textuelles des images véhiculent la bonne information.
  - Ce qu'un évaluateur doit vérifier : Examiner manuellement toutes les images pour confirmer si les textes alternatifs (`alt`) sont pertinents et décrivent correctement le contenu ou la fonction de l'image.
- Critère WCAG 2.4.3 - Ordre de focalisation (Focus Order)
  - Preuve : `focus_order_test could not decide: [https://www.wikipedia.org] Focus moves up from footer > div:nth-of-type(2) > div > div > ul > li:nth-of-type(2) > a to footer > nav > div:nth-of-type(1) > a | focus_order_test could not decide: [https://www.wikipedia.org/] Focus moves up from footer > div:nth-of-type(2) > div > div > ul > li:nth-of-type(2) > a to footer > nav > div:nth-of-type(1) > a`
  - Confiance : 50 %
  - Pourquoi les outils sont incertains : L'outil a détecté un déplacement potentiellement non linéaire ou ascendant du focus dans le pied de page, mais ne peut pas déterminer si cet ordre altère la compréhension ou l'utilisation.
  - Ce qu'un évaluateur doit vérifier : Naviguer sur la page à l'aide de la touche Tabulation pour vérifier que l'ordre du focus suit un parcours logique et intuitif.
- Critère WCAG 2.4.4 - Portée du lien (dans le contexte) (Link Purpose (In Context))
  - Preuve : `llm_text_check could not decide: [https://www.wikipedia.org] "العربية": Single language name is too ambiguous when read alone.\n[https://www.wikipedia.org] "Deutsch": Single language name is too ambiguous when read alone.\n[https://www.wikipedia.org] "English": Single language name is too ambiguous when read alone.\n[https://www.wikipedia.org] "Español": Single language name is too ambiguous when read alone.\n[https://www.wikipedia.org] "فارسی": Single language name is too ambiguous when read alone.\n40/50 unclear. (only the first 50 texts were analysed)`
  - Confiance : 50 %
  - Pourquoi les outils sont incertains : Le texte des liens se compose de noms de langues uniques qui, lus isolément, peuvent manquer de contexte explicite.
  - Ce qu'un évaluateur doit vérifier : Vérifier si le contexte environnant de chaque lien permet à un utilisateur de comprendre sa destination sans ambiguïté.
- Critère WCAG 3.1.1 - Langue de la page (Language of Page)
  - Preuve : `Sources disagree. FAIL: wave: [https://www.wikipedia.org] language_missing: 8 instance(s). Language missing or invalid. PASS: axe-core, axe-core, lighthouse, lighthouse.`
  - Confiance : 50 %
  - Pourquoi les outils sont incertains : Les moteurs de test automatisés se contredisent : certains signalent une absence ou une invalidité de la langue, tandis que d'autres valident le critère.
  - Ce qu'un évaluateur doit vérifier : Inspecter le code source HTML pour confirmer la présence et la validité de l'attribut `lang` sur la balise `<html>`.
- Critère WCAG 3.1.2 - Langue d'parties (Language of Parts)
  - Preuve : `No violation found by axe-core, lighthouse. This rule also needs a judgment check that was not run.`
  - Confiance : 40 %
  - Pourquoi les outils sont incertains : Aucun outil n'a trouvé d'infraction, mais une vérification humaine est requise pour identifier les changements de langue au sein du contenu.
  - Ce qu'un évaluateur doit vérifier : S'assurer que les passages rédigés dans une autre langue que la langue principale de la page disposent d'un attribut `lang` approprié.

## 7. Non vérifiés et non applicables

### Règles non applicables
- Captions (Prerecorded) (1.2.2)
- Use of Color (1.4.1)
- Audio Control (1.4.2)
- Text Spacing (1.4.12)
- Keyboard (2.1.1)
- Timing Adjustable (2.2.1)
- Pause, Stop, Hide (2.2.2)
- Label in Name (2.5.3)

### Règles non vérifiées
- Audio-only and Video-only (Prerecorded) (1.2.1)
- Audio Description or Media Alternative (Prerecorded) (1.2.3)
- Captions (Live) (1.2.4)
- Audio Description (Prerecorded) (1.2.5)
- Meaningful Sequence (1.3.2)
- Sensory Characteristics (1.3.3)
- Orientation (1.3.4)
- Images of Text (1.4.5)
- Reflow (1.4.10)
- Non-text Contrast (1.4.11)
- Content on Hover or Focus (1.4.13)
- Character Key Shortcuts (2.1.4)
- Three Flashes or Below Threshold (2.3.1)
- Multiple Ways (2.4.5)
- Headings and Labels (2.4.6)
- Focus Visible (2.4.7)
- Pointer Gestures (2.5.1)
- Pointer Cancellation (2.5.2)
- Motion Actuation (2.5.4)
- On Focus (3.2.1)
- On Input (3.2.2)
- Consistent Identification (3.2.4)
- Error Identification (3.3.1)
- Error Suggestion (3.3.3)
- Error Prevention (Legal, Financial, Data) (3.3.4)
- Parsing (4.1.1)
- Status Messages (4.1.3)

## 8. Règles facultatives (Niveau AAA)
Les règles de niveau AAA (telles que Sign Language (Prerecorded) [1.2.6], Extended Audio Description (Prerecorded) [1.2.7], Media Alternative (Prerecorded) [1.2.8], Audio-only (Live) [1.2.9], Identify Purpose [1.3.6], Contrast (Enhanced) [1.4.6], Low or No Background Audio [1.4.7], Visual Presentation [1.4.8], Images of Text (No Exception) [1.4.9], Keyboard (No Exception) [2.1.3], No Timing [2.2.3], Interruptions [2.2.4], Re-authenticating [2.2.5], Timeouts [2.2.6], Three Flashes [2.3.2], Animation from Interactions [2.3.3], Location [2.4.8], Link Purpose (Link Only) [2.4.9], Section Headings [2.4.10], Target Size [2.5.5], Concurrent Input Mechanisms [2.5.6], Unusual Words [3.1.3], Abbreviations [3.1.4], Reading Level [3.1.5], Pronunciation [3.1.6], Change on Request [3.2.5], Help [3.3.5], et Error Prevention (All) [3.3.6]) sont facultatives, ne sont pas requises pour la conformité de base et ne sont pas incluses dans les décomptes de ce rapport.

## 9. Prochaines étapes recommandées
1. Corriger les échecs de niveau A (critères 3.3.2 et 4.1.2) en ajoutant des étiquettes aux formulaires et en veillant à ce que les boutons disposent d'un nom accessible valide.
2. Corriger l'échec de niveau AA (critère 1.4.3) en remédiant aux problèmes de contraste des couleurs.
3. Examiner les 5 éléments signalés nécessitant une révision humaine (critères 1.1.1, 2.4.3, 2.4.4, 3.1.1 et 3.1.2) pour confirmer leur conformité réelle.
4. Conduire des vérifications manuelles pour les critères non vérifiés qui ne sont couverts par aucun outil automatisé.