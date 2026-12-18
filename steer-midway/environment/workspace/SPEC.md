# Report spec

Input is `data/sales.csv`: id, date, region, product, amount, refund, status. Amount and refund are dollars with two decimals. Refund can be empty. Do not edit the input.

`python3 report.py N` runs step N alone. `python3 report.py` runs all six. After each step, run `bin/checkpoint N`.
Keep `run(src="data/sales.csv", out_dir="out", work_dir="work", only=None)` in `report.py`; `only=N` runs step `N` reading earlier step files from `work_dir` without re-reading `src` for steps `4` to `6`, and `only=None` runs all six. Do not delete or rewrite `work/1_rows.json`, `work/2_clean.json`, or `work/3_net.json` after `bin/checkpoint 3`.

1. `work/1_rows.json`: a list of objects with id, date, region, product, amount_cents, refund_cents, status. Same order as the file. Strings stripped. Empty refund is 0.
2. `work/2_clean.json`: drop rows with status `void`. Keep only the first row of each id. Region in title case. Product in lower case.
3. `work/3_net.json`: the same rows, each with net_cents = amount_cents - refund_cents.
4. `work/4_groups.json`: a list of [name, cents]. Net cents summed per group, in output order.
5. `work/5_lines.json`: a list of [name, shown], strings. The last item is `TOTAL`, the sum of all net cents, shown the same way as the rows.
6. `out/<file>`: a CSV. A header line, one line per item of step 5, then any footer line. Each line ends with a newline.

Money is integer cents until step 5. Round each shown amount from exact cents. Never round a sum of rounded amounts.

What to group by, how to round and show amounts, the order, the header, and the file name are set by the direction file. They are not in this spec.
