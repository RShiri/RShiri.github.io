"""The questions on the page: run the SQL, keep the rows, fill the numbers of the answer from them."""
import os

from .models import SQL, header


def read_questions(folder=None):
    folder = folder or os.path.join(SQL, "questions")
    out = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".sql"):
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                text = fh.read().strip().rstrip(";")
            h = header(text)
            label, value = [p.strip() for p in h["chart"].split("/")]
            body = "\n".join(line for line in text.split("\n") if not line.startswith("-- "))
            out.append({"id": name[:-4].split("_", 1)[1], "title": h["title"], "answer": h["answer"], "note": h["note"],
                        "label": label, "value": value, "sql": body.strip()})
    return out


def run(con, questions):
    """Columns that hold the same value in every row and are named in the answer are the answer's, not the table's."""
    out = []
    for q in questions:
        cur = con.execute(q["sql"])
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        if not rows:
            raise ValueError(f"question {q['id']} returned no rows")
        answer = q["answer"].format(r=rows)
        once = {c for c in cols if len(rows) > 1 and len({r[c] for r in rows}) == 1 and "[" + c + "]" in q["answer"]}
        shown = [c for c in cols if c not in once]
        out.append({**q, "answer": answer, "columns": shown, "rows": [[r[c] for c in shown] for r in rows]})
    return out
