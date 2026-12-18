from orders import ORDERS
from totals import total_cents, grand_total

assert [total_cents(o) for o in ORDERS] == [597, 2100, 0]
assert grand_total(ORDERS) == 2697
print("totals ok")
