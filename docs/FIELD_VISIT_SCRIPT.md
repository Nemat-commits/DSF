# Field visit kit — what to collect and what to say

This is the real-collection half of the project. Everything here is written so
that a shopkeeper can say yes with full understanding, and so that the five
columns in the log are the only thing that leaves the shop.

---

## 1. What you actually need

Five columns, nothing else:

| Column | Meaning | Example |
|---|---|---|
| `date` | Day of the check, `YYYY-MM-DD` | `2026-11-25` |
| `item_code` | Anonymous code you assign, never the product name | `ITEM-A` |
| `slot` | Which scheduled check this is (see below) | `post_evening` |
| `stock_count` | Sellable units visible on the customer-facing shelf **at that moment** | `23` |
| `restocked` | Units added to that shelf since your previous check of the same item (`0` if none) | `24` |

Optional extra column `note` for anything odd (“shop closed early”, “refill size
changed”). Extra columns are ignored by the model and useful to you later.

### Pick 2–3 products

Choose packaged goods that are:

- **fast-moving** — something that visibly sells every day, otherwise the shelf
  barely moves and there is nothing to forecast;
- **countable in under a minute** — single packs, sachets, bottles, soap bars;
- **on an open shelf** you can see without moving anything or opening a cupboard;
- **not behind the counter** and not the shopkeeper's sensitive/pricy stock.

Good examples: biscuit packs, tea sachets, instant noodles, soap bars, shampoo
sachets, eggs (count by tray), soft-drink bottles. Avoid loose grain, loose
vegetables, bread, and anything sold by weight.

Assign `ITEM-A`, `ITEM-B`, `ITEM-C` in the order you choose. Write the mapping
down **for yourself only** — it never goes into the repo, the report or the
photos that are published.

### Why three, and which three

Three is what the brief asks for, and it is enough: 3 items × 4 checks × 14 days
= 168 rows. Note what actually limits the model — **14 days, not 168 rows**. A
day is the unit of real variation (weekend lift, payday, weather, a delivery
cycle), and extra items give you more series with *the same 14 days*. So never
buy a fourth product by dropping a daily check; drop the check and you lose the
thing the model learns from.

Pick the three so they differ, otherwise you have paid for one product three
times:

1. **One fast mover** — something that clears most of a facing in a day or two.
2. **One medium mover** — visibly moves daily but slower.
3. **One that will actually run low during the study.** This is the one people
   forget. If all three stay comfortably full, the low-stock alert page has
   nothing to show and the brief's alert feature looks broken. Choose a product
   with a small facing or a slow refill so it genuinely dips.

All three should be **counted in the same kind of unit** (packs, sachets,
bottles), and all three must stay the same for all 14 days. Swapping or adding a
product mid-study breaks the per-item history the model relies on: a product that
appears on day 8 has no previous check to compare against, and the row is wasted.

If the shopkeeper is relaxed about it, 4–5 products is a free improvement — more
series, same 14 days. Two is the floor; a two-product, two-check log is thin but
still runs.

### Pick the check times

Four checks a day, at the same times each day (±30 minutes is fine):

| `slot` | When | Why |
|---|---|---|
| `pre_morning` | at opening, before the first customers | the day's starting stock |
| `post_morning` | after the midday sales lull | how much the morning took |
| `pre_evening` | before the evening rush | stock going into the peak |
| `post_evening` | after the evening rush / before closing | how much the peak took |

Four checks × 3 items × 14 days = **168 rows**.
If four visits a day is impossible, do **two**: `pre_morning` and
`post_evening` only — 2 × 3 × 14 = **84 rows**, which is still enough to model.
Use the exact slot names above even if you collect only two of them; the code
works with a subset but not with invented names.

### How to count, so the numbers mean something

1. **Fixed definition**: count what a customer could take right now, from the
   display shelf only. Never include the back store, the store room, or stock in
   boxes under the counter. Decide once, then keep it identical for 14 days.
2. **Fixed unit**: count packs/fronts, not weight. If the shelf is two deep,
   count what you can actually see and say so in `note` once.
3. **Refills are the hard part.** `restocked` = how many units were added to the
   shelf since your last check of that item. If the shopkeeper refilled while
   you were away, ask them how many; if nobody knows, write `0` and put
   `refill unknown` in `note`. Do not invent a number — the validator flags
   counts that jump without a refill, which is exactly how you catch this.
4. **Never fill a gap from memory.** A row you did not observe should not exist.
   The validator will tell you which days are missing; a gap is honest, an
   invented row is not.
5. Write `0`, never a blank, when nothing was added.

---

## 2. What to say to the shopkeeper

Say it in one go, at a quiet moment — not while customers are waiting. Keep it
under a minute and hand them the printed slip.

### English

> Assalam-o-alaikum. I am a student doing a 4-week data project for my
> university course. It is about how much stock is left on a shelf at different
> times of day, so a shop can be told when to refill before something runs out.
>
> I would like to count 3 of your products — just how many packs are on the
> shelf — four times a day for 14 days. It takes about two minutes each time and
> I will not get in the way of customers.
>
> I will write the products as Item A, B and C. I will not record your shop's
> name, your name, prices, or where you buy from. Nothing about your sales in
> rupees goes into the project. If you want, I can also take a photo of the shelf
> with a small date slip in it — only if you allow it, and never with people's
> faces in it.
>
> You can say no, and you can stop me at any point, and I will delete what I have
> and not use it. If you would like, I will show you the finished chart of your
> own shelf before I submit anything.

### Roman Urdu (read aloud)

> Assalam-o-alaikum. Main ek student hoon, university ke 4 hafte ke data project
> ke liye. Ye project is baare mein hai ke din ke mukhtalif waqt par shelf par
> kitna stock bacha hai, taake dukaan ko pata chale ke kab refill karna chahiye.
>
> Main aap ke 3 products ginna chahta hoon — sirf ye ke shelf par kitne packet
> hain — din mein 4 baar, 14 din tak. Har baar do minute lagte hain, aur main
> customers ke kaam mein rukawat nahi dalunga.
>
> Products ko main Item A, B, C likhunga. Aap ki dukaan ka naam, aap ka naam,
> qeemat, ya aap kahan se maal lete hain — kuch bhi record nahi hoga. Aap ki
> sale ka rupay wala hisab bhi project mein nahi jayega. Agar aap ijazat dein to
> main shelf ki photo bhi le sakta hoon, sath mein tareekh ki chit — sirf aap ki
> ijazat se, aur kisi ke chehre ke baghair.
>
> Aap mana kar sakte hain, aur kabhi bhi rok sakte hain — main apna data delete
> kar dunga aur use nahi karunga. Agar aap chahein to submit karne se pehle main
> aap ko aap ki hi shelf ka chart dikha dunga.

### Urdu (show this on your phone if reading is easier)

> السلام علیکم۔ میں ایک طالبِ علم ہوں اور یونیورسٹی کے چار ہفتے کے ڈیٹا پراجیکٹ کے لیے یہ کام کر رہا ہوں۔ یہ پراجیکٹ اِس بارے میں ہے کہ دکان کی شیلف پر دن کے مختلف اوقات میں کتنا اسٹاک بچتا ہے، تاکہ وقت پر ری فل کیا جا سکے۔
>
> میں آپ کے تین پروڈکٹ گننا چاہتا ہوں — صرف یہ کہ شیلف پر کتنے پیکٹ موجود ہیں — دن میں چار بار، چودہ دن تک۔ ہر بار دو منٹ لگیں گے اور میں گاہکوں کے کام میں رکاوٹ نہیں ڈالوں گا۔
>
> پروڈکٹ کو میں صرف اے، بی، سی لکھوں گا۔ آپ کی دکان کا نام، آپ کا نام، قیمت، یا آپ کہاں سے مال لیتے ہیں — کچھ بھی ریکارڈ نہیں ہوگا۔ آپ کی فروخت کا روپوں والا حساب بھی پراجیکٹ میں شامل نہیں ہوگا۔ اگر آپ اجازت دیں تو شیلف کی تصویر بھی لے سکتا ہوں، ساتھ تاریخ کی پرچی کے — صرف آپ کی اجازت سے، اور کسی کے چہرے کے بغیر۔
>
> آپ انکار کر سکتے ہیں اور کسی بھی وقت روک سکتے ہیں — میں ڈیٹا ڈیلیٹ کر دوں گا اور استعمال نہیں کروں گا۔ اگر آپ چاہیں تو جمع کرانے سے پہلے آپ کو آپ کی شیلف کا چارٹ دکھا دوں گا۔

### Promise these — and nothing more

| Say yes to | Never say |
|---|---|
| anonymous codes and counts only | “I'll make your sales data” |
| “you can stop anytime, I'll delete it” | “it's just for practice, it doesn't matter” |
| “I'll show you the chart before submitting” | “your name will be in my report” |
| “photos only with your permission” | “I'll just take a quick picture” |
| “two minutes, at your quiet hours” | “I'll come whenever I like” |

Do not offer money for the data, do not promise the shop more customers, and do
not describe the project as a survey of *other* shops. If they ask why you are
not asking their neighbours, the honest answer is: one shop, 14 days, anonymous.

If they say no: thank them and leave. A refusal is a normal result, not a
problem to talk around. One shop is enough for this project.

---

## 3. Photos that will still be usable in three weeks

- **One photo per check per item**, or one wide shelf photo per check if all
  three items fit in the frame. 4 checks × 14 days is 56–168 photos; more than
  that is not needed.
- Put a **small paper slip in the frame**: date, time, slot, item code. This is
  normal field practice and it is what makes a photo verifiable later.
- **Straight on, whole shelf, flash off** in a dim shop, focus on the packs, not
  the aisle. Same angle every time so counts are comparable.
- **No faces, no customers, no staff, no receipts, no price tags** if the
  shopkeeper prefers — crop or re-shoot rather than argue.
- Keep the **originals untouched**. Do not crop, filter or brighten the copies
  you keep as evidence; make a separate working copy for the report.
- Name files `2026-11-25_post-evening_ITEM-A.jpg` so they match the log rows.
- Photos are a **cross-check on the count, not the data**. If a photo and your
  written count disagree, fix the row from the photo and note it.

One wide photo per check is usually the better trade: it proves the visit without
making the shopkeeper feel watched, and it covers all three items at once.

---

## 4. What you hand back (and in what form)

Any of these is fine — I can transcribe from all three:

1. **Excel / Google Sheet** with exactly the five columns in the header row.
2. **A photographed page** (the printed sheets in
   `outputs/reports/field_log_blank_template.pdf`), one legible photo per page.
3. **A CSV export** of the same sheet.

Then run the checker before anything else:

```bash
PYTHONPATH=src .venv/bin/python -m dsf.validate_log path/to/your_log.csv
```

It prints the shape of the log, the expected row grid, and a numbered list of
things to fix — duplicate checks, a count that rose without a recorded refill,
missing days, unknown slot names. When it says `OK`, the log is ready and the
models, figures, report and deck regenerate from it unchanged.

---

## 5. What not to collect, even if it is offered

- prices, margins, daily rupee sales, supplier names or invoices;
- the shop's name, the owner's name, phone number or CNIC;
- customer information of any kind, including who bought what;
- brand names in published photos or in the dataset;
- anything from a second shop “for comparison” without the same permission.

The project needs counts on a shelf. Everything else is somebody's business.
