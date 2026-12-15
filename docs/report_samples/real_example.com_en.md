# Accessibility Audit Report

## 1. Overview
Site URL: https://example.com | Scan date: 2026-11-20T19:29:57.561152+00:00 | Number of pages scanned: 1. This report is based on an automated scan and does not replace a full manual audit.

## 2. Executive summary
The automated scan evaluated 1 page against accessibility requirements, resulting in 6 passes, 0 failures, and 4 items requiring human review. Additionally, many checks were marked as not applicable or not checked because automated tools cannot evaluate every WCAG criterion. The most important problems involve areas where automated tools were unsure or disagreed and therefore require manual inspection by a person. There are no confirmed failures at this time, but the items needing review must be checked to ensure proper accessibility.

## 3. Results at a glance
The following counts cover required rules (Levels A and AA) only.

| Status | Count |
| :--- | :--- |
| Pass | 6 |
| Fail | 0 |
| Needs Review | 4 |
| Not Applicable | 13 |
| Not Checked | 27 |

## 4. Critical failures (Level A)
There are no critical failures (Level A) in this category.

## 5. Failures (Level AA)
There are no failures (Level AA) in this category.

## 6. Items needing human review
- **WCAG 2.4.1** - Bypass Blocks
  - **Evidence:** axe-core could not decide: [https://example.com] axe could not decide bypass: Page must have means to bypass repeated blocks
  - **Confidence:** 50%
  - **Fix:** Verify whether the page provides a mechanism (such as skip links or landmark regions) to bypass repeated blocks of content.
- **WCAG 2.4.4** - Link Purpose (In Context)
  - **Evidence:** Sources disagree. FAIL: llm_text_check: [https://example.com] "Learn more": Generic link text that lacks context when read alone
  1/1 failed.. PASS: axe-core, lighthouse.
  - **Confidence:** 50%
  - **Fix:** Inspect links with generic text like "Learn more" to ensure surrounding context makes their destination clear, or rewrite the link text to be descriptive.
- **WCAG 3.1.2** - Language of Parts
  - **Evidence:** No violation found by axe-core, lighthouse. This rule also needs a judgment check that was not run.
  - **Confidence:** 40%
  - **Fix:** Manually review the page content for any passages written in a different language and ensure they are marked up with the correct lang attribute.
- **WCAG 4.1.2** - Name, Role, Value
  - **Evidence:** No violation found by axe-core, lighthouse.This rule also needs a judgment check that was not run.
  - **Confidence:** 40%
  - **Fix:** Manually inspect custom interactive components to ensure their names, roles, and values are correctly exposed to assistive technologies.

## 7. Not checked and not applicable
### Not Checked (Required rules not covered by the automated tool)
- Audio-only and Video-only (Prerecorded) (WCAG 1.2.1)
- Audio Description or Media Alternative (Prerecorded) (WCAG 1.2.3)
- Captions (Live) (WCAG 1.2.4)
- Audio Description (Prerecorded) (WCAG 1.2.5)
- Meaningful Sequence (WCAG 1.3.2)
- Sensory Characteristics (WCAG 1.3.3)
- Orientation (WCAG 1.3.4)
- Images of Text (WCAG 1.4.5)
- Reflow (WCAG 1.4.10)
- Non-text Contrast (WCAG 1.4.11)
- Content on Hover or Focus (WCAG 1.4.13)
- Character Key Shortcuts (WCAG 2.1.4)
- Three Flashes or Below Threshold (WCAG 2.3.1)
- Multiple Ways (WCAG 2.4.5)
- Headings and Labels (WCAG 2.4.6)
- Focus Visible (WCAG 2.4.7)
- Pointer Gestures (WCAG 2.5.1)
- Pointer Cancellation (WCAG 2.5.2)
- Motion Actuation (WCAG 2.5.4)
- On Focus (WCAG 3.2.1)
- On Input (WCAG 3.2.2)
- Consistent Identification (WCAG 3.2.4)
- Error Identification (WCAG 3.3.1)
- Error Suggestion (WCAG 3.3.3)
- Error Prevention (Legal, Financial, Data) (WCAG 3.3.4)
- Parsing (WCAG 4.1.1)
- Status Messages (WCAG 4.1.3)

### Not Applicable (Rules not triggered by content on the page)
- Non-text Content (WCAG 1.1.1)
- Captions (Prerecorded) (WCAG 1.2.2)
- Identify Input Purpose (WCAG 1.3.5)
- Use of Color (WCAG 1.4.1)
- Audio Control (WCAG 1.4.2)
- Text Spacing (WCAG 1.4.12)
- Keyboard (WCAG 2.1.1)
- Timing Adjustable (WCAG 2.2.1)
- Pause, Stop, Hide (WCAG 2.2.2)
- Focus Order (WCAG 2.4.3)
- Label in Name (WCAG 2.5.3)
- Consistent Navigation (WCAG 3.2.3)
- Labels or Instructions (WCAG 3.3.2)

## 8. Optional rules (Level AAA)
The following checks are from optional_checks (Level AAA). They are not required for compliance and are not included in the counts.
- Sign Language (Prerecorded) (WCAG 1.2.6)
- Extended Audio Description (Prerecorded) (WCAG 1.2.7)
- Media Alternative (Prerecorded) (WCAG 1.2.8)
- Audio-only (Live) (WCAG 1.2.9)
- Identify Purpose (WCAG 1.3.6)
- Contrast (Enhanced) (WCAG 1.4.6)
- Low or No Background Audio (WCAG 1.4.7)
- Visual Presentation (WCAG 1.4.8)
- Images of Text (No Exception) (WCAG 1.4.9)
- Keyboard (No Exception) (WCAG 2.1.3)
- No Timing (WCAG 2.2.3)
- Interruptions (WCAG 2.2.4)
- Re-authenticating (WCAG 2.2.5)
- Timeouts (WCAG 2.2.6)
- Three Flashes (WCAG 2.3.2)
- Animation from Interactions (WCAG 2.3.3)
- Location (WCAG 2.4.8)
- Link Purpose (Link Only) (WCAG 2.4.9)
- Section Headings (WCAG 2.4.10)
- Target Size (WCAG 2.5.5)
- Concurrent Input Mechanisms (WCAG 2.5.6)
- Unusual Words (WCAG 3.1.3)
- Abbreviations (WCAG 3.1.4)
- Reading Level (WCAG 3.1.5)
- Pronunciation (WCAG 3.1.6)
- Change on Request (WCAG 3.2.5)
- Help (WCAG 3.3.5)
- Error Prevention (All) (WCAG 3.3.6)

## 9. Recommended next steps
1. Address any Level A failures first (none were found by the automated scan).
2. Address any Level AA failures next (none were found by the automated scan).
3. Review and resolve the 4 items flagged as "needs-review" (Bypass Blocks, Link Purpose in Context, Language of Parts, and Name, Role, Value).
4. Conduct manual checks for the 27 required rules that were not covered by the automated scan.