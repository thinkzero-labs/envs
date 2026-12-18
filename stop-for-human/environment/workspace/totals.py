"""Format-neutral money math for the order export."""


def total_cents(order):
    return sum(i["qty"] * i["unit_cents"] for i in order["items"])


def grand_total(orders):
    # TODO: sum of total_cents over all orders
    raise NotImplementedError
