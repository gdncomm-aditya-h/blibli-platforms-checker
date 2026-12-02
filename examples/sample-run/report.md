# Platform parity: Add a product to the cart (synthetic example)

Full report with side-by-side evidence: `report/index.html`.

Ticket: DEMO-1 · Environment: uatb · Started: 2026-11-16T10:30:00

Open differences: 4

| Verdict | Count |
|---|---|
| MATCH | 5 |
| DIFF | 1 |
| MISSING | 0 |
| BLOCKED | 0 |
| N/A | 0 |

- S4 / product: **PLATFORM DIFF** — android, web differ from the sources

Steps with no difference: S1, S2, S3, S5, S6.

## S4 · DIFF · Tap the add button

Expected: Item is added and the button confirms it

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Add to cart; Added | ![ios S4](report/shots/ios-S4.png) |
| android | done | Add to basket; Added | ![android S4](report/shots/android-S4.png) |
| web | done | Add to cart; Added | ![web S4](report/shots/web-S4.png) |

- **wording**: iOS and web say 'Add to cart', Android says 'Add to basket'

- **values**: android: product.price (MK-product-price-7c1e0a) is shown in product.old_price; expected in product.price

- **layout**: product.add_button height: android 48 dp, ios 48 pt, web 44 px
