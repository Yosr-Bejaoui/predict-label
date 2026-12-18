# Rapport d'audit d'accessibilité

## 1. Aperçu
URL du site : https://example.com
Date de l'analyse : 2026-11-01T12:05:00+00:00
Nombre de pages analysées : 4
Ce rapport présente les résultats d'une analyse automatisée et ne remplace pas un audit humain complet.

## 2. Résumé exécutif
L'analyse automatisée a examiné 4 pages et a identifié plusieurs problèmes nécessitant une attention corrective, notamment des échecs de niveau A et AA. Certains éléments n'ont pu être déterminés avec certitude par les outils et requièrent une vérification humaine. Les comptes ci-dessous couvrent uniquement les règles requises pour les niveaux A et AA.

## 3. Résultats en un coup d'œil
| Statut | Nombre |
|---|---|
| pass | 1 |
| fail | 2 |
| needs-review | 1 |
| not-applicable | 1 |
| not-checked | 1 |

Ces comptes couvrent les règles requises (Niveaux A et AA) uniquement.

## 4. Échecs critiques (Niveau A)
- **Critère WCAG 1.1.1** : Non-text content has a text alternative
  - **Preuve** : 3 <img> elements have no alt attribute on the homepage.
  - **Confiance** : 95 %
  - **Correction pratique** : Ajouter un attribut alt descriptif à chaque élément `<img>` concerné sur la page d'accueil.

Exemple de correction :

```html
<img src="logo.png" alt="Logo de la société">
<div role="dialog" aria-modal="true" aria-label="Cookies">...</div>
```

## 5. Échecs (Niveau AA)
- **Critère WCAG 1.4.3** : Minimum contrast
  - **Preuve** : Body text #999 on #fff has a contrast ratio of 2.8:1 (minimum 4.5:1).
  - **Confiance** : 90 %
  - **Correction pratique** : Modifier la couleur du texte du corps (#999) ou l'arrière-plan (#fff) pour atteindre un ratio de contraste d'au moins 4.5:1.

## 6. Éléments nécessitant une révision humaine
- **Critère WCAG 2.1.2** : No keyboard trap
  - **Preuve** : Keyboard test could not tab out of the cookie dialog; axe-core found no issue.
  - **Confiance** : 50 %
  - **Pourquoi les outils sont incertains** : Le test clavier n'a pas pu sortir de la boîte de dialogue des cookies, mais l'outil automatisé n'a détecté aucun problème formel. Une personne doit tester manuellement la navigation au clavier pour s'assurer qu'aucun piège n'existe.

## 7. Non vérifiés et non applicables
Règles non applicables :
- **Critère WCAG 1.2.2** : Captions (prerecorded)

Règles non vérifiées :
- **Critère WCAG 1.3.2** : Meaningful sequence

## 8. Règles optionnelles (Niveau AAA)
Les vérifications suivantes font partie des règles optionnelles (Niveau AAA). Elles ne sont pas requises pour la conformité de base et ne sont pas incluses dans les comptes globaux :
- **Critère WCAG 1.2.6** : Sign language (prerecorded) (Statut : not-checked)
- **Critère WCAG 1.4.6** : Enhanced contrast (Statut : fail, Confiance : 80 %, Preuve : Link text #767676 on #fff has a ratio of 4.5:1 (AAA needs 7:1).)

## 9. Prochaines étapes recommandées
1. Corriger les échecs de niveau A (critère 1.1.1).
2. Corriger les échecs de niveau AA (critère 1.4.3).
3. Effectuer une révision humaine pour les éléments nécessitant une attention particulière (critère 2.1.2).
4. Procéder à des vérifications manuelles pour les règles non vérifiées (critère 1.3.2).