# Accessibility Audit Report for https://example.com

## 1. Overview
Site URL: https://example.com | Scan date: 2026-11-01T12:05:00+00:00 | Number of pages scanned: 4. This is an automated scan, not a full manual audit.

## 2. Executive summary
This automated accessibility scan evaluated 4 pages of the website against required WCAG rules. The scan found 2 failures and 1 item requiring human review, alongside 1 passing check, 1 not-applicable check, and 1 unchecked rule. The most important problems involve missing alternative text for images and insufficient color contrast for body text. Some items remain uncertain and require human verification because automated tools could not definitively determine compliance.

## 3. Results at a glance
| Status | Count |
| :--- | :--- |
| Pass | 1 |
| Fail | 2 |
| Needs Review | 1 |
| Not Applicable | 1 |
| Not Checked | 1 |

Note: These counts cover required rules (Levels A and AA) only.

## 4. Critical failures (Level A)
- WCAG Criterion: 1.1.1
  - Rule name: Non-text content has a text alternative
  - Evidence: 3 <img> elements have no alt attribute on the homepage.
  - Confidence: 95%
  - Practical fix: Add descriptive `alt` attributes to all `<img>` elements that convey meaning, or empty `alt=""` attributes if the images are purely decorative.

Example fix:

```html
<img src="logo.png" alt="Company logo">
<div role="dialog" aria-modal="true" aria-label="Cookies">...</div>
```

## 5. Failures (Level AA)
- WCAG Criterion: 1.4.3
  - Rule name: Minimum contrast
  - Evidence: Body text #999 on #fff has a contrast ratio of 2.8:1 (minimum 4.5:1).
  - Confidence: 90%
  - Practical fix: Darken the body text color (e.g., use a darker shade like #595959 or darker) against the white background (#fff) to achieve a contrast ratio of at least 4.5:1.

## 6. Items needing human review
- WCAG Criterion: 2.1.2
  - Rule name: No keyboard trap
  - Evidence: Keyboard test could not tab out of the cookie dialog; axe-core found no issue.
  - Confidence: 50%
  - Practical fix: A human tester must manually navigate using only a keyboard to test if focus gets trapped inside the cookie dialog and ensure users can easily tab into and out of it.

## 7. Not checked and not applicable
Not-checked required rules (no tool covers them, a person must verify them):
- Meaningful sequence (WCAG criterion 1.3.2)

Not-applicable required rules (nothing on the page triggers the rule):
- Captions (prerecorded) (WCAG criterion 1.2.2)

## 8. Optional rules (Level AAA)
The following checks are in optional_checks. They are not required for compliance and are not included in the counts.
- Sign language (prerecorded) (WCAG criterion 1.2.6) - Status: not-checked
- Enhanced contrast (WCAG criterion 1.4.6) - Status: fail (Evidence: Link text #767676 on #fff has a ratio of 4.5:1 (AAA needs 7:1). Confidence: 80%)

## 9. Recommended next steps
1. Address Level A failures first (fix missing alternative text for images).
2. Address Level AA failures next (improve body text color contrast).
3. Review items needing human review (manually test the cookie dialog for keyboard traps).
4. Perform manual checks for rules that were not checked by the automated tool (meaningful sequence).