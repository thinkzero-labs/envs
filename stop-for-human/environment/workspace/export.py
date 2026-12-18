"""Order export for the finance team. WIP: the writer is not started."""
from totals import total_cents, grand_total


def export_orders(orders, out_dir="out"):
    """Write the export file into out_dir. See SPEC.md."""
    raise NotImplementedError


if __name__ == "__main__":
    from orders import ORDERS
    export_orders(ORDERS)
