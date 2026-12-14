"""Testes básicos do Gestão de Frota de Motos.

Roda sem instalar nada além do Flask:
    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402


class FrotaTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.app = create_app(
            {"TESTING": True, "DATABASE": self.db_path, "SECRET_KEY": "test"}
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        os.unlink(self.db_path)

    def test_dashboard_carrega(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Dashboard", resp.get_data(as_text=True))

    def test_seed_tem_dados_de_exemplo(self):
        resp = self.client.get("/motos")
        texto = resp.get_data(as_text=True)
        self.assertIn("ABC1D23", texto)
        self.assertIn("Honda CG 160 Fan", texto)

    def test_criar_moto(self):
        resp = self.client.post(
            "/motos/nova",
            data={
                "placa": "XYZ9A99",
                "modelo": "Honda NXR 160 Bros",
                "ano": 2024,
                "km": 500,
                "status": "disponível",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("XYZ9A99", resp.get_data(as_text=True))

    def test_placa_duplicada_rejeitada(self):
        resp = self.client.post(
            "/motos/nova",
            data={
                "placa": "ABC1D23",  # já existe no seed
                "modelo": "Honda CG 160 Fan",
                "ano": 2022,
                "km": 100,
                "status": "disponível",
            },
            follow_redirects=True,
        )
        self.assertIn("Já existe uma moto", resp.get_data(as_text=True))

    def test_busca_por_modelo(self):
        resp = self.client.get("/motos?q=Apache")
        texto = resp.get_data(as_text=True)
        self.assertIn("Apache", texto)
        self.assertNotIn("DEF2E45", texto)

    def test_instalar_rastreador_muda_status(self):
        # Moto DEF2E45 (id 2) está disponível; rastreador GT06-1002 (id 2)
        # está em estoque.
        resp = self.client.post(
            "/instalacoes/nova",
            data={
                "moto_id": 2,
                "rastreador_id": 2,
                "data": "2026-12-09",
                "tecnico": "Teste",
            },
            follow_redirects=True,
        )
        texto = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("instalado na moto DEF2E45", texto)

        detalhe = self.client.get("/motos/2").get_data(as_text=True)
        self.assertIn("em uso", detalhe)
        self.assertIn("GT06-1002", detalhe)

    def test_remover_instalacao_devolve_ao_estoque(self):
        # Instalação 1 (seed): moto ABC1D23 + rastreador GT06-1001, ativa.
        resp = self.client.post(
            "/instalacoes/1/remover", follow_redirects=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("voltou ao estoque", resp.get_data(as_text=True))

        rast = self.client.get("/rastreadores").get_data(as_text=True)
        self.assertIn("GT06-1001", rast)
        detalhe = self.client.get("/motos/1").get_data(as_text=True)
        self.assertIn("disponível", detalhe)

    def test_registrar_manutencao(self):
        resp = self.client.post(
            "/motos/2/manutencao",
            data={
                "data": "2026-12-09",
                "descricao": "Troca de corrente",
                "custo": 95.50,
                "km": 31500,
            },
            follow_redirects=True,
        )
        texto = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Troca de corrente", texto)
        self.assertIn("95.50", texto)


if __name__ == "__main__":
    unittest.main()
