"""Transactional PostgreSQL refresh and numbered SQL report export."""

import os, re, gzip, csv
import psycopg
from pipeline import ROOT, OUT


def refresh():
    folder = OUT / "sql"
    folder.mkdir(exist_ok=True)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute((ROOT / "sql/schema.sql").read_text())
        conn.execute("TRUNCATE riq.raw_customers")
        with (
            gzip.open(OUT / "customers.csv.gz", "rb") as f,
            conn.cursor().copy(
                "COPY riq.raw_customers FROM STDIN WITH CSV HEADER"
            ) as cp,
        ):
            while block := f.read(65536):
                cp.write(block)
        conn.execute("CALL refresh_star()")
        conn.execute("REFRESH MATERIALIZED VIEW arm_stats")
        conn.execute("ANALYZE fact_campaign_outcome")
        if conn.execute(
            "select count(*),sum(conversion) from customer_trial"
        ).fetchone() != (64000, 578):
            raise ValueError("Warehouse reconciliation failed")
        for section in re.split(r"(?m)^-- ", (ROOT / "sql/questions.sql").read_text())[
            1:
        ]:
            label, query = section.split("\n", 1)
            cur = conn.execute(query)
            with (folder / (label[:2] + ".csv")).open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow([col.name for col in cur.description])
                w.writerows(cur)
            print(label)


if __name__ == "__main__":
    refresh()
