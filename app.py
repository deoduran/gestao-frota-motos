"""Gestão de Frota de Motos — Flask + SQLite.

Projeto de portfólio: cadastro de motos, controle de estoque de
rastreadores GPS, registro de instalações e histórico de manutenção.

Inspirado no trabalho real com frota de motos (controle de estoque e
instalação de rastreadores), mas com dados 100% fictícios — nenhuma
informação real de empresa, cliente ou veículo.

Como rodar:
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
    pip install -r requirements.txt
    flask --app app run --debug     # ou: python app.py

O banco SQLite é criado automaticamente na primeira execução e já vem
com dados de exemplo (comando `flask --app app seed` recria o seed).
"""

import os
import sqlite3
from datetime import date

from flask import (
    Flask,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

STATUS_MOTO = ["disponível", "em uso", "em manutenção"]
STATUS_RASTREADOR = ["em estoque", "instalado", "defeito"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS motos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    placa TEXT NOT NULL UNIQUE,
    modelo TEXT NOT NULL,
    ano INTEGER NOT NULL,
    km INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'disponível'
);

CREATE TABLE IF NOT EXISTS rastreadores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    modelo TEXT NOT NULL,
    serial TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'em estoque'
);

CREATE TABLE IF NOT EXISTS instalacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    moto_id INTEGER NOT NULL REFERENCES motos (id),
    rastreador_id INTEGER NOT NULL REFERENCES rastreadores (id),
    data TEXT NOT NULL,
    tecnico TEXT NOT NULL,
    ativa INTEGER NOT NULL DEFAULT 1,
    data_remocao TEXT
);

CREATE TABLE IF NOT EXISTS manutencoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    moto_id INTEGER NOT NULL REFERENCES motos (id),
    data TEXT NOT NULL,
    descricao TEXT NOT NULL,
    custo REAL NOT NULL DEFAULT 0,
    km INTEGER
);
"""

# ---------------------------------------------------------------------------
# Dados de exemplo (fictícios)
# ---------------------------------------------------------------------------
SEED_MOTOS = [
    # placa, modelo, ano, km, status
    ("ABC1D23", "Honda CG 160 Fan", 2022, 18400, "em uso"),
    ("DEF2E45", "Honda CG 160 Fan", 2021, 31200, "disponível"),
    ("GHI3F67", "Yamaha Factor 150", 2023, 9800, "disponível"),
    ("JKL4G89", "TVS Apache RTR 200 4V", 2025, 2500, "em uso"),
    ("MNO5H01", "Honda CG 160 Titan", 2020, 45100, "em manutenção"),
    ("PQR6J23", "Yamaha YBR 125 Factor", 2019, 52300, "disponível"),
]

SEED_RASTREADORES = [
    # modelo, serial, status
    ("GT06", "GT06-1001", "instalado"),
    ("GT06", "GT06-1002", "em estoque"),
    ("TK103", "TK103-2041", "instalado"),
    ("ST4315U", "ST43-3301", "em estoque"),
    ("GT06", "GT06-1003", "em estoque"),
    ("TK103", "TK103-2042", "defeito"),
]

SEED_INSTALACOES = [
    # placa da moto, serial do rastreador, data, técnico
    ("ABC1D23", "GT06-1001", "2026-11-10", "Carlos Silva"),
    ("JKL4G89", "TK103-2041", "2026-12-02", "Ana Souza"),
]

SEED_MANUTENCOES = [
    # placa da moto, data, descrição, custo, km
    ("MNO5H01", "2026-12-05", "Troca de óleo e filtro", 120.00, 45000),
    ("MNO5H01", "2026-11-20", "Troca de pastilha de freio", 85.00, 44800),
    ("DEF2E45", "2026-10-15", "Revisão geral", 250.00, 30000),
]


# ---------------------------------------------------------------------------
# Banco de dados
# ---------------------------------------------------------------------------
def get_db():
    """Abre (ou reutiliza) a conexão SQLite da requisição atual."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path=None, seed=True):
    """Cria as tabelas e, se o banco estiver vazio, insere o seed."""
    path = db_path or current_app.config["DATABASE"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    vazio = db.execute("SELECT COUNT(*) FROM motos").fetchone()[0] == 0
    if seed and vazio:
        seed_db(db)
    db.commit()
    db.close()


def seed_db(db):
    """Insere os dados de exemplo (fictícios)."""
    for placa, modelo, ano, km, status in SEED_MOTOS:
        db.execute(
            "INSERT INTO motos (placa, modelo, ano, km, status)"
            " VALUES (?, ?, ?, ?, ?)",
            (placa, modelo, ano, km, status),
        )
    for modelo, serial, status in SEED_RASTREADORES:
        db.execute(
            "INSERT INTO rastreadores (modelo, serial, status)"
            " VALUES (?, ?, ?)",
            (modelo, serial, status),
        )
    for placa, serial, data, tecnico in SEED_INSTALACOES:
        moto_id = db.execute(
            "SELECT id FROM motos WHERE placa = ?", (placa,)
        ).fetchone()["id"]
        rast_id = db.execute(
            "SELECT id FROM rastreadores WHERE serial = ?", (serial,)
        ).fetchone()["id"]
        db.execute(
            "INSERT INTO instalacoes (moto_id, rastreador_id, data, tecnico)"
            " VALUES (?, ?, ?, ?)",
            (moto_id, rast_id, data, tecnico),
        )
    for placa, data, descricao, custo, km in SEED_MANUTENCOES:
        moto_id = db.execute(
            "SELECT id FROM motos WHERE placa = ?", (placa,)
        ).fetchone()["id"]
        db.execute(
            "INSERT INTO manutencoes (moto_id, data, descricao, custo, km)"
            " VALUES (?, ?, ?, ?, ?)",
            (moto_id, data, descricao, custo, km),
        )


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev"),
        DATABASE=os.path.join(app.instance_path, "frota.db"),
    )
    if test_config:
        app.config.update(test_config)

    init_db(app.config["DATABASE"])

    app.teardown_appcontext(close_db)

    # ------------------------------- Dashboard -----------------------------
    @app.route("/")
    def index():
        db = get_db()
        total_motos = db.execute("SELECT COUNT(*) FROM motos").fetchone()[0]
        motos_por_status = {
            row["status"]: row["n"]
            for row in db.execute(
                "SELECT status, COUNT(*) AS n FROM motos GROUP BY status"
            )
        }
        total_rast = db.execute(
            "SELECT COUNT(*) FROM rastreadores"
        ).fetchone()[0]
        rast_estoque = db.execute(
            "SELECT COUNT(*) FROM rastreadores WHERE status = 'em estoque'"
        ).fetchone()[0]
        rast_instalados = db.execute(
            "SELECT COUNT(*) FROM rastreadores WHERE status = 'instalado'"
        ).fetchone()[0]
        rast_defeito = db.execute(
            "SELECT COUNT(*) FROM rastreadores WHERE status = 'defeito'"
        ).fetchone()[0]
        em_manutencao = db.execute(
            "SELECT * FROM motos WHERE status = 'em manutenção'"
            " ORDER BY modelo, placa"
        ).fetchall()
        ultimas_instalacoes = db.execute(
            "SELECT i.*, m.placa, m.modelo, r.serial, r.modelo AS rast_modelo"
            " FROM instalacoes i"
            " JOIN motos m ON m.id = i.moto_id"
            " JOIN rastreadores r ON r.id = i.rastreador_id"
            " ORDER BY i.data DESC, i.id DESC LIMIT 5"
        ).fetchall()
        return render_template(
            "index.html",
            total_motos=total_motos,
            motos_por_status=motos_por_status,
            total_rast=total_rast,
            rast_estoque=rast_estoque,
            rast_instalados=rast_instalados,
            rast_defeito=rast_defeito,
            em_manutencao=em_manutencao,
            ultimas_instalacoes=ultimas_instalacoes,
        )

    # --------------------------------- Motos -------------------------------
    @app.route("/motos")
    def listar_motos():
        q = request.args.get("q", "").strip()
        status = request.args.get("status", "")
        sql = "SELECT * FROM motos WHERE 1 = 1"
        params = []
        if q:
            sql += " AND (placa LIKE ? OR modelo LIKE ?)"
            params += [f"%{q}%", f"%{q}%"]
        if status in STATUS_MOTO:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY modelo, placa"
        motos = get_db().execute(sql, params).fetchall()
        return render_template(
            "motos.html",
            motos=motos,
            q=q,
            status=status,
            status_list=STATUS_MOTO,
        )

    @app.route("/motos/nova", methods=["GET", "POST"])
    def nova_moto():
        erro = None
        if request.method == "POST":
            placa = request.form["placa"].strip().upper()
            modelo = request.form["modelo"].strip()
            ano = request.form.get("ano", type=int)
            km = request.form.get("km", 0, type=int) or 0
            status = request.form["status"]
            if not placa or not modelo:
                erro = "Placa e modelo são obrigatórios."
            elif not ano or ano < 1990 or ano > 2027:
                erro = "Informe um ano válido (1990 a 2027)."
            elif km < 0:
                erro = "A quilometragem não pode ser negativa."
            elif status not in STATUS_MOTO:
                erro = "Status inválido."
            else:
                try:
                    db = get_db()
                    db.execute(
                        "INSERT INTO motos (placa, modelo, ano, km, status)"
                        " VALUES (?, ?, ?, ?, ?)",
                        (placa, modelo, ano, km, status),
                    )
                    db.commit()
                    flash(f"Moto {placa} cadastrada.")
                    return redirect(url_for("listar_motos"))
                except sqlite3.IntegrityError:
                    erro = f"Já existe uma moto com a placa {placa}."
        if erro:
            flash(erro, "erro")
        return render_template(
            "moto_form.html", moto=None, status_list=STATUS_MOTO
        )

    @app.route("/motos/<int:moto_id>")
    def detalhe_moto(moto_id):
        db = get_db()
        moto = db.execute(
            "SELECT * FROM motos WHERE id = ?", (moto_id,)
        ).fetchone()
        if moto is None:
            flash("Moto não encontrada.", "erro")
            return redirect(url_for("listar_motos"))
        instalacao_ativa = db.execute(
            "SELECT i.*, r.modelo AS rast_modelo, r.serial"
            " FROM instalacoes i"
            " JOIN rastreadores r ON r.id = i.rastreador_id"
            " WHERE i.moto_id = ? AND i.ativa = 1",
            (moto_id,),
        ).fetchone()
        manutencoes = db.execute(
            "SELECT * FROM manutencoes WHERE moto_id = ? ORDER BY data DESC",
            (moto_id,),
        ).fetchall()
        total_manutencao = db.execute(
            "SELECT COALESCE(SUM(custo), 0) FROM manutencoes WHERE moto_id = ?",
            (moto_id,),
        ).fetchone()[0]
        return render_template(
            "moto_detalhe.html",
            moto=moto,
            instalacao_ativa=instalacao_ativa,
            manutencoes=manutencoes,
            total_manutencao=total_manutencao,
            hoje=date.today().isoformat(),
        )

    @app.route("/motos/<int:moto_id>/editar", methods=["GET", "POST"])
    def editar_moto(moto_id):
        db = get_db()
        moto = db.execute(
            "SELECT * FROM motos WHERE id = ?", (moto_id,)
        ).fetchone()
        if moto is None:
            flash("Moto não encontrada.", "erro")
            return redirect(url_for("listar_motos"))
        erro = None
        if request.method == "POST":
            placa = request.form["placa"].strip().upper()
            modelo = request.form["modelo"].strip()
            ano = request.form.get("ano", type=int)
            km = request.form.get("km", 0, type=int) or 0
            status = request.form["status"]
            if not placa or not modelo:
                erro = "Placa e modelo são obrigatórios."
            elif not ano or ano < 1990 or ano > 2027:
                erro = "Informe um ano válido (1990 a 2027)."
            elif km < 0:
                erro = "A quilometragem não pode ser negativa."
            elif status not in STATUS_MOTO:
                erro = "Status inválido."
            else:
                try:
                    db.execute(
                        "UPDATE motos SET placa = ?, modelo = ?, ano = ?,"
                        " km = ?, status = ? WHERE id = ?",
                        (placa, modelo, ano, km, status, moto_id),
                    )
                    db.commit()
                    flash(f"Moto {placa} atualizada.")
                    return redirect(url_for("detalhe_moto", moto_id=moto_id))
                except sqlite3.IntegrityError:
                    erro = f"Já existe outra moto com a placa {placa}."
        if erro:
            flash(erro, "erro")
        return render_template(
            "moto_form.html", moto=moto, status_list=STATUS_MOTO
        )

    @app.route("/motos/<int:moto_id>/excluir", methods=["POST"])
    def excluir_moto(moto_id):
        db = get_db()
        moto = db.execute(
            "SELECT * FROM motos WHERE id = ?", (moto_id,)
        ).fetchone()
        if moto is None:
            flash("Moto não encontrada.", "erro")
        else:
            ativa = db.execute(
                "SELECT COUNT(*) FROM instalacoes"
                " WHERE moto_id = ? AND ativa = 1",
                (moto_id,),
            ).fetchone()[0]
            if ativa:
                flash(
                    "Não dá para excluir: a moto tem um rastreador instalado."
                    " Remova a instalação primeiro.",
                    "erro",
                )
            else:
                db.execute(
                    "DELETE FROM manutencoes WHERE moto_id = ?", (moto_id,)
                )
                db.execute(
                    "DELETE FROM instalacoes WHERE moto_id = ?", (moto_id,)
                )
                db.execute("DELETE FROM motos WHERE id = ?", (moto_id,))
                db.commit()
                flash(f"Moto {moto['placa']} excluída.")
        return redirect(url_for("listar_motos"))

    @app.route("/motos/<int:moto_id>/manutencao", methods=["POST"])
    def nova_manutencao(moto_id):
        db = get_db()
        moto = db.execute(
            "SELECT * FROM motos WHERE id = ?", (moto_id,)
        ).fetchone()
        if moto is None:
            flash("Moto não encontrada.", "erro")
            return redirect(url_for("listar_motos"))
        data = request.form["data"] or date.today().isoformat()
        descricao = request.form["descricao"].strip()
        custo = request.form.get("custo", 0, type=float) or 0
        km = request.form.get("km", type=int)
        if not descricao:
            flash("Descreva o serviço feito.", "erro")
        elif custo < 0:
            flash("O custo não pode ser negativo.", "erro")
        else:
            db.execute(
                "INSERT INTO manutencoes (moto_id, data, descricao, custo, km)"
                " VALUES (?, ?, ?, ?, ?)",
                (moto_id, data, descricao, custo, km),
            )
            db.commit()
            flash("Manutenção registrada.")
        return redirect(url_for("detalhe_moto", moto_id=moto_id))

    # ----------------------------- Rastreadores -----------------------------
    @app.route("/rastreadores")
    def listar_rastreadores():
        status = request.args.get("status", "")
        sql = "SELECT * FROM rastreadores WHERE 1 = 1"
        params = []
        if status in STATUS_RASTREADOR:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY modelo, serial"
        rastreadores = get_db().execute(sql, params).fetchall()
        return render_template(
            "rastreadores.html",
            rastreadores=rastreadores,
            status=status,
            status_list=STATUS_RASTREADOR,
        )

    @app.route("/rastreadores/novo", methods=["GET", "POST"])
    def novo_rastreador():
        erro = None
        if request.method == "POST":
            modelo = request.form["modelo"].strip()
            serial = request.form["serial"].strip().upper()
            status = request.form["status"]
            if not modelo or not serial:
                erro = "Modelo e serial são obrigatórios."
            elif status not in STATUS_RASTREADOR:
                erro = "Status inválido."
            else:
                try:
                    db = get_db()
                    db.execute(
                        "INSERT INTO rastreadores (modelo, serial, status)"
                        " VALUES (?, ?, ?)",
                        (modelo, serial, status),
                    )
                    db.commit()
                    flash(f"Rastreador {serial} cadastrado.")
                    return redirect(url_for("listar_rastreadores"))
                except sqlite3.IntegrityError:
                    erro = f"Já existe um rastreador com o serial {serial}."
        if erro:
            flash(erro, "erro")
        return render_template(
            "rastreador_form.html",
            rastreador=None,
            status_list=STATUS_RASTREADOR,
        )

    @app.route("/rastreadores/<int:rast_id>/editar", methods=["GET", "POST"])
    def editar_rastreador(rast_id):
        db = get_db()
        rast = db.execute(
            "SELECT * FROM rastreadores WHERE id = ?", (rast_id,)
        ).fetchone()
        if rast is None:
            flash("Rastreador não encontrado.", "erro")
            return redirect(url_for("listar_rastreadores"))
        erro = None
        if request.method == "POST":
            modelo = request.form["modelo"].strip()
            serial = request.form["serial"].strip().upper()
            status = request.form["status"]
            if not modelo or not serial:
                erro = "Modelo e serial são obrigatórios."
            elif status not in STATUS_RASTREADOR:
                erro = "Status inválido."
            elif status != "instalado" and rast["status"] == "instalado":
                ativa = db.execute(
                    "SELECT COUNT(*) FROM instalacoes"
                    " WHERE rastreador_id = ? AND ativa = 1",
                    (rast_id,),
                ).fetchone()[0]
                if ativa:
                    erro = (
                        "O rastreador está instalado numa moto."
                        " Remova a instalação antes de mudar o status."
                    )
            if not erro:
                try:
                    db.execute(
                        "UPDATE rastreadores SET modelo = ?, serial = ?,"
                        " status = ? WHERE id = ?",
                        (modelo, serial, status, rast_id),
                    )
                    db.commit()
                    flash(f"Rastreador {serial} atualizado.")
                    return redirect(url_for("listar_rastreadores"))
                except sqlite3.IntegrityError:
                    erro = f"Já existe outro rastreador com o serial {serial}."
        if erro:
            flash(erro, "erro")
        return render_template(
            "rastreador_form.html",
            rastreador=rast,
            status_list=STATUS_RASTREADOR,
        )

    @app.route("/rastreadores/<int:rast_id>/excluir", methods=["POST"])
    def excluir_rastreador(rast_id):
        db = get_db()
        rast = db.execute(
            "SELECT * FROM rastreadores WHERE id = ?", (rast_id,)
        ).fetchone()
        if rast is None:
            flash("Rastreador não encontrado.", "erro")
        elif rast["status"] == "instalado":
            flash(
                "Não dá para excluir: o rastreador está instalado numa moto.",
                "erro",
            )
        else:
            db.execute(
                "DELETE FROM instalacoes WHERE rastreador_id = ?", (rast_id,)
            )
            db.execute("DELETE FROM rastreadores WHERE id = ?", (rast_id,))
            db.commit()
            flash(f"Rastreador {rast['serial']} excluído.")
        return redirect(url_for("listar_rastreadores"))

    # ----------------------------- Instalações ------------------------------
    @app.route("/instalacoes")
    def listar_instalacoes():
        instalacoes = get_db().execute(
            "SELECT i.*, m.placa, m.modelo, r.serial, r.modelo AS rast_modelo"
            " FROM instalacoes i"
            " JOIN motos m ON m.id = i.moto_id"
            " JOIN rastreadores r ON r.id = i.rastreador_id"
            " ORDER BY i.ativa DESC, i.data DESC, i.id DESC"
        ).fetchall()
        return render_template("instalacoes.html", instalacoes=instalacoes)

    @app.route("/instalacoes/nova", methods=["GET", "POST"])
    def nova_instalacao():
        db = get_db()
        motos = db.execute(
            "SELECT * FROM motos ORDER BY modelo, placa"
        ).fetchall()
        disponiveis = db.execute(
            "SELECT * FROM rastreadores WHERE status = 'em estoque'"
            " ORDER BY modelo, serial"
        ).fetchall()
        erro = None
        if request.method == "POST":
            moto_id = request.form.get("moto_id", type=int)
            rast_id = request.form.get("rastreador_id", type=int)
            data = request.form["data"] or date.today().isoformat()
            tecnico = request.form["tecnico"].strip()
            moto = db.execute(
                "SELECT * FROM motos WHERE id = ?", (moto_id,)
            ).fetchone()
            rast = db.execute(
                "SELECT * FROM rastreadores WHERE id = ?", (rast_id,)
            ).fetchone()
            if moto is None:
                erro = "Escolha uma moto."
            elif rast is None:
                erro = "Escolha um rastreador."
            elif rast["status"] != "em estoque":
                erro = "Esse rastreador não está em estoque."
            elif not tecnico:
                erro = "Informe o técnico responsável."
            else:
                ja_instalado = db.execute(
                    "SELECT COUNT(*) FROM instalacoes"
                    " WHERE moto_id = ? AND ativa = 1",
                    (moto_id,),
                ).fetchone()[0]
                if ja_instalado:
                    erro = "Essa moto já tem um rastreador instalado."
                else:
                    db.execute(
                        "INSERT INTO instalacoes"
                        " (moto_id, rastreador_id, data, tecnico)"
                        " VALUES (?, ?, ?, ?)",
                        (moto_id, rast_id, data, tecnico),
                    )
                    db.execute(
                        "UPDATE rastreadores SET status = 'instalado'"
                        " WHERE id = ?",
                        (rast_id,),
                    )
                    db.execute(
                        "UPDATE motos SET status = 'em uso' WHERE id = ?",
                        (moto_id,),
                    )
                    db.commit()
                    flash(
                        f"Rastreador {rast['serial']} instalado na moto"
                        f" {moto['placa']}."
                    )
                    return redirect(url_for("listar_instalacoes"))
        if erro:
            flash(erro, "erro")
        return render_template(
            "instalacao_form.html",
            motos=motos,
            rastreadores=disponiveis,
            hoje=date.today().isoformat(),
        )

    @app.route("/instalacoes/<int:inst_id>/remover", methods=["POST"])
    def remover_instalacao(inst_id):
        db = get_db()
        inst = db.execute(
            "SELECT * FROM instalacoes WHERE id = ?", (inst_id,)
        ).fetchone()
        if inst is None or not inst["ativa"]:
            flash("Instalação não encontrada ou já removida.", "erro")
        else:
            db.execute(
                "UPDATE instalacoes SET ativa = 0, data_remocao = ?"
                " WHERE id = ?",
                (date.today().isoformat(), inst_id),
            )
            db.execute(
                "UPDATE rastreadores SET status = 'em estoque'"
                " WHERE id = ?",
                (inst["rastreador_id"],),
            )
            outras = db.execute(
                "SELECT COUNT(*) FROM instalacoes"
                " WHERE moto_id = ? AND ativa = 1 AND id != ?",
                (inst["moto_id"], inst_id),
            ).fetchone()[0]
            if not outras:
                db.execute(
                    "UPDATE motos SET status = 'disponível' WHERE id = ?",
                    (inst["moto_id"],),
                )
            db.commit()
            flash("Instalação removida. Rastreador voltou ao estoque.")
        return redirect(url_for("listar_instalacoes"))

    # ------------------------------ Comandos CLI ----------------------------
    @app.cli.command("seed")
    def seed_command():
        """Apaga os dados e recria o banco com os dados de exemplo."""
        db = sqlite3.connect(current_app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.executescript(
            "DROP TABLE IF EXISTS manutencoes;"
            "DROP TABLE IF EXISTS instalacoes;"
            "DROP TABLE IF EXISTS rastreadores;"
            "DROP TABLE IF EXISTS motos;"
        )
        db.executescript(SCHEMA)
        seed_db(db)
        db.commit()
        db.close()
        print("Banco recriado com os dados de exemplo.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
