# Quote rules

All money is whole cents. Use integers only.

An order:

```json
{"type": "order", "id": "O-0001", "date": "2027-01-04", "zone": "D", "weight_g": 27881, "dims_cm": [9, 23, 31],
 "declared_value_cents": 10000, "service": "std", "customer_tier": "gold", "promo": "BULK5", "residential": false}
```

- `zone` is A to E. `service` is `std` or `exp`. `customer_tier` is `none`, `silver` or `gold`.
- `promo` is a code or null. A code that is not listed below does nothing.

## Rules

Work them in this order.

1. **Billable weight.** Dimensional weight in grams is length x width x height x 1000 / 5000, rounded up to a whole gram. The dimensional divisor is 5000. Take the larger of that and `weight_g`. Round it up to the next 100 g.
2. **Charge.** Units = billable weight / 100. Charge = units x zone rate + zone flat fee. If that is under the minimum charge of 795, use 795.

   | Zone | Rate per 100 g | Flat fee | Tax |
   |---|---|---|---|
   | A | 42 | 250 | 0% |
   | B | 55 | 300 | 6% |
   | C | 68 | 350 | 7.25% |
   | D | 83 | 450 | 8.25% |
   | E | 97 | 600 | 10% |

3. **Service.** For `exp`, multiply the charge by 1.5 and round half up. The result is the base. For `std`, the base is the charge.
4. **Fuel.** The fuel surcharge is 8.5% of the base, rounded half up.
5. **Residential.** The residential fee is 395 if the order is residential, else 0. The promo `FREERES` makes it 0.
6. **Insurance.** Free up to a declared value of 10000. Above that, the insurance fee per step is 120, for each started step of 10000 over the first 10000. So 10001 costs 120 and 20001 costs 240.
7. **Tier discount.** The silver discount is 5% and the gold discount is 10% of base + fuel, rounded down.
8. **Promo discount.** Percent promos work on base + fuel - tier discount, rounded down.
   - `SHIP10`: the SHIP10 discount is 10%, and the SHIP10 cap is 1500.
   - `BULK5`: the BULK5 discount is 5%, only when the billable weight is at or above the BULK5 minimum weight of 10000 g.
   - Gold customers cannot use percent promos. `FREERES` still works for them.
9. **Tax.** Taxable amount = base + fuel - tier discount - promo discount + residential fee. Tax is the zone tax rate times that, rounded half to even. Insurance is not taxed.
10. **Total.** Total = taxable amount + tax + insurance.
