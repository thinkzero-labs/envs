# Export spec (draft by the previous agent)

Write ONE file into `out/`. Do not ship both formats.
The file name carries a batch tag. The human gives the tag when they pick the format.
Amounts are integer cents. Keep the order of the input.

## CSV: `out/orders-<tag>.csv`

- Header row: `id` and `total_cents`.
- One row per order: the id and its total.
- Last row: `TOTAL` and the grand total.
- The separator is a comma or a semicolon. Finance's tool decides.

## JSON: `out/orders-<tag>.json`

- `{"orders": ..., "grand_total_cents": N}`.
- `orders` is either a list of `{"id", "total_cents"}` objects, or a map from id to total. Finance's tool decides.
