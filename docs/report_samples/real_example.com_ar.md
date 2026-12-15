# تقرير تدقيق إمكانية الوصول لـ WCAG
## 1. Overview
رابط الموقع: https://example.com، تاريخ الفحص: 2026-11-20T19:33:28.283740+00:00، عدد الصفحات المفحوصة: 1، وهذا الفحص هو تقييم آلي ولا يمثل تدقيقاً بشرياً كاملاً.

## 2. Executive summary
أظهر الفحص الآلي للموقع عدم وجود أي إخفاقات مؤكدة، مع وجود بعض البنود التي تتطلب مراجعة بشرية للتحقق منها بدقة. تركزت النتائج الإيجابية على اجتياز بعض المعايير الأساسية مثل التباين الأدنى وحجم النص، بينما تبقى هناك حاجة لفحص يدوي شامل للعديد من المعايير الأخرى التي لا يستطيع الفحص الآلي تغطيتها. لا يمكن اعتبار الموقع ممتثلاً بشكل كامل بناءً على هذا الفحص وحده نظراً لوجود عناصر تحايل وتناقضات بين أدوات الفحص تتطلب تدخلاً بشرياً.

## 3. Results at a glance
تغطي هذه الأعداد القواعد المطلوبة (المستويين A و AA) فقط.

| الحالة | العدد |
| :--- | :--- |
| اجتياز (pass) | 6 |
| إخفاق (fail) | 0 |
| يحتاج إلى مراجعة (needs-review) | 4 |
| غير منطقي التطبيق (not-applicable) | 13 |
| لم يتم فحصه (not-checked) | 27 |

## 4. Critical failures (Level A)
لا توجد إخفاقات حرجة من المستوى A.

## 5. Failures (Level AA)
لا توجد إخفاقات من المستوى AA.

## 6. Items needing human review
- المعيار 2.4.1 (Bypass Blocks):
  - اسم القاعدة: Bypass Blocks
  - الأدلة: axe-core could not decide: [https://example.com] axe could not decide bypass: Page must have means to bypass repeated blocks
  - نسبة الثقة: 50%
  - الإصلاح العملي: تأكد من وجود وسائل لتجاوز الكتل المتكررة مثل روابط التخطي إلى المحتوى الرئيسي.
- المعيار 2.4.4 (Link Purpose (In Context)):
  - اسم القاعدة: Link Purpose (In Context)
  - الأدلة: Sources disagree. FAIL: llm_text_check: [https://example.com] "Learn more": Generic link text does not describe the destination.
1/1 failed.. PASS: axe-core, lighthouse.
  - نسبة الثقة: 50%
  - الإصلاح العملي: استبدل نصوص الروابط العامة مثل "اعرف المزيد" بنصوص وصفية توضح وجهة الرابط بدقة.
- المعيار 3.1.2 (Language of Parts):
  - اسم القاعدة: Language of Parts
  - الأدلة: No violation found by axe-core, lighthouse. This rule also needs a judgment check that was not run.
  - نسبة الثقة: 40%
  - الإصلاح العملي: تحقق يدوياً من تحديد لغات الأجزاء المختلفة التي تختلف عن اللغة الرئيسية للصفحة باستخدام سمة lang.
- المعيار 4.1.2 (Name, Role, Value):
  - اسم القاعدة: Name, Role, Value
  - الأدلة: No violation found by axe-core, lighthouse.This rule also needs a judgment check that was not run.
  - نسبة الثقة: 40%
  - الإصلاح العملي: تحقق يدوياً من أن جميع عناصر واجهة المستخدم لها أسماء وأدوار وقيم صحيحة ومعرفة لتقنيات المساعدة.

## 7. Not checked and not applicable
البنود التي لم يتم فحصها (لا توجد أداة تغطيها، ويجب على الشخص التحقق منها):
- Audio-only and Video-only (Prerecorded) (المعيار 1.2.1)
- Audio Description or Media Alternative (Prerecorded) (المعيار 1.2.3)
- Captions (Live) (المعيار 1.2.4)
- Audio Description (Prerecorded) (المعيار 1.2.5)
- Meaningful Sequence (المعيار 1.3.2)
- Sensory Characteristics (المعيار 1.3.3)
- Orientation (المعيار 1.3.4)
- Images of Text (المعيار 1.4.5)
- Reflow (المعيار 1.4.10)
- Non-text Contrast (المعيار 1.4.11)
- Content on Hover or Focus (المعيار 1.4.13)
- Character Key Shortcuts (المعيار 2.1.4)
- Three Flashes or Below Threshold (المعيار 2.3.1)
- Multiple Ways (المعيار 2.4.5)
- Headings and Labels (المعيار 2.4.6)
- Focus Visible (المعيار 2.4.7)
- Pointer Gestures (المعيار 2.5.1)
- Pointer Cancellation (المعيار 2.5.2)
- Motion Actuation (المعيار 2.5.4)
- On Focus (المعيار 3.2.1)
- On Input (المعيار 3.2.2)
- Consistent Identification (المعيار 3.2.4)
- Error Identification (المعيار 3.3.1)
- Error Suggestion (المعيار 3.3.3)
- Error Prevention (Legal, Financial, Data) (المعيار 3.3.4)
- Parsing (المعيار 4.1.1)
- Status Messages (المعيار 4.1.3)

البنود غير منطقية التطبيق (لا يوجد شيء في الصفحة يفعّل القاعدة):
- Non-text Content (المعيار 1.1.1)
- Captions (Prerecorded) (المعيار 1.2.2)
- Identify Input Purpose (المعيار 1.3.5)
- Use of Color (المعيار 1.4.1)
- Audio Control (المعيار 1.4.2)
- Text Spacing (المعيار 1.4.12)
- Keyboard (المعيار 2.1.1)
- Timing Adjustable (المعيار 2.2.1)
- Pause, Stop, Hide (المعيار 2.2.2)
- Focus Order (المعيار 2.4.3)
- Label in Name (المعيار 2.5.3)
- Consistent Navigation (المعيار 3.2.3)
- Labels or Instructions (المعيار 3.3.2)

## 8. Optional rules (Level AAA)
تتضمن القواعد الاختيارية (Level AAA) المعايير التالية: Sign Language (Prerecorded) (المعيار 1.2.6)، Extended Audio Description (Prerecorded) (المعيار 1.2.7)، Media Alternative (Prerecorded) (المعيار 1.2.8)، Audio-only (Live) (المعيار 1.2.9)، Identify Purpose (المعيار 1.3.6)، Contrast (Enhanced) (المعيار 1.4.6)، Low or No Background Audio (المعيار 1.4.7)، Visual Presentation (المعيار 1.4.8)، Images of Text (No Exception) (المعيار 1.4.9)، Keyboard (No Exception) (المعيار 2.1.3)، No Timing (المعيار 2.2.3)، Interruptions (المعيار 2.2.4)، Re-authenticating (المعيار 2.2.5)، Timeouts (المعيار 2.2.6)، Three Flashes (المعيار 2.3.2)، Animation from Interactions (المعيار 2.3.3)، Location (المعيار 2.4.8)، Link Purpose (Link Only) (المعيار 2.4.9)، Section Headings (المعيار 2.4.10)، Target Size (المعيار 2.5.5)، Concurrent Input Mechanisms (المعيار 2.5.6)، Unusual Words (المعيار 3.1.3)، Abbreviations (المعيار 3.1.4)، Reading Level (المعيار 3.1.5)، Pronunciation (المعيار 3.1.6)، Change on Request (المعيار 3.2.5)، Help (المعيار 3.3.5)، Error Prevention (All) (المعيار 3.3.6). هذه القواعد غير مطلوبة للامتثال وليست مشمولة في عدد النتائج.

## 9. Recommended next steps
1. مراجعة البنود التي تحتاج إلى مراجعة بشرية (Level A و Level AA) ومعالجة المشاكل المذكورة فيها مثل تخطي الكتل ونصوص الروابط ولغة الأجزاء وأسماء العناصر.
2. إجراء فحص يدوي وشامل للبندين (2.4.1 و 2.4.4) حيث أظهرت الأدلة تفاوتاً أو عدم يقين من الأدوات الآلية.
3. استكمال الفحص اليدوي لجميع البنود التي لم يتم فحصها من قبل الأدوات (not-checked) لضمان تغطية متطلبات المستوى A والمستوى AA بالكامل.