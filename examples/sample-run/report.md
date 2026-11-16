# Platform parity: Add a product to the cart (synthetic example)

Ticket: DEMO-1 · Environment: uatb · Started: 2026-11-16T10:30:00

| Verdict | Count |
|---|---|
| MATCH | 5 |
| DIFF | 1 |
| MISSING | 0 |
| BLOCKED | 0 |
| N/A | 0 |

## S1 · MATCH · Open the home page

Expected: Home page shows with a search box

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Search products | ![ios S1](report/shots/ios-S1.png) |
| android | done | Search products | ![android S1](report/shots/android-S1.png) |
| web | done | Search products | ![web S1](report/shots/web-S1.png) |

## S2 · MATCH · Search for 'notebook'

Expected: Results list shows notebooks

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | 12 results | ![ios S2](report/shots/ios-S2.png) |
| android | done | 12 results | ![android S2](report/shots/android-S2.png) |
| web | done | 12 results | ![web S2](report/shots/web-S2.png) |

## S3 · MATCH · Open the first result

Expected: Product page shows name and price

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Notebook A5; Rp 25.000 | ![ios S3](report/shots/ios-S3.png) |
| android | done | Notebook A5; Rp 25.000 | ![android S3](report/shots/android-S3.png) |
| web | done | Notebook A5; Rp 25.000 | ![web S3](report/shots/web-S3.png) |

## S4 · DIFF · Tap the add button

Expected: Item is added and the button confirms it

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Add to cart; Added | ![ios S4](report/shots/ios-S4.png) |
| android | done | Add to basket; Added | ![android S4](report/shots/android-S4.png) |
| web | done | Add to cart; Added | ![web S4](report/shots/web-S4.png) |

- **wording**: iOS and web say 'Add to cart', Android says 'Add to basket'

## S5 · MATCH · Open the cart

Expected: Cart shows 1 item and the total

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Cart (1); Total Rp 25.000 | ![ios S5](report/shots/ios-S5.png) |
| android | done | Cart (1); Total Rp 25.000 | ![android S5](report/shots/android-S5.png) |
| web | done | Cart (1); Total Rp 25.000 | ![web S5](report/shots/web-S5.png) |

## S6 · MATCH · Go to checkout

Expected: Checkout page shows the address step

| Platform | Status | Observed | Screenshot |
|---|---|---|---|
| ios | done | Address | ![ios S6](report/shots/ios-S6.png) |
| android | done | Address | ![android S6](report/shots/android-S6.png) |
| web | done | Address | ![web S6](report/shots/web-S6.png) |

- **elements** (allowed): Android shows the system back arrow, iOS shows a back chevron
