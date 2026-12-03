# -*- coding: utf-8 -*-
"""Remove APENAS o post story agendado criado pelo preview do copo (descartado)."""
import os, sqlite3
ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, "database", "afiliadopro.db")
PID = 164506964701945
c = sqlite3.connect(DB)
row = c.execute("SELECT id,product_id,channel,status,external_post_id,"
                "published_at,substr(caption,1,60) FROM posts WHERE id=?", (PID,)).fetchone()
print("antes:", row)
if row and row[3] == "agendado" and row[4] is None and row[5] is None \
        and "Copo Térmico Personalizado" in (row[6] or ""):
    c.execute("DELETE FROM posts WHERE id=?", (PID,))
    c.commit()
    print("REMOVIDO post orfao do preview (id=%s)" % PID)
else:
    print("NAO removido: nao confere com o artefato esperado")
c.close()
