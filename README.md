# Gestão de Frota de Motos

Sistema web para gerenciar uma frota de motos: cadastro de veículos, controle de estoque de rastreadores GPS, registro de instalações e histórico de manutenção — tudo num dashboard simples.

> **Atenção:** todos os dados do projeto são fictícios. O projeto foi inspirado no trabalho real com controle de frota e instalação de rastreadores, mas não usa nenhum dado real de empresa, cliente ou veículo.

## Demo no celular

Versão de teste que abre direto no celular, sem instalar nada: https://muse.ai/s/gestao-de-frota-de-motos-teste-vf6xh768xaxqxln/5-qLWMGhmdYqeMN0tUKb8lQXpA8kKP-Ft06t2cOr1W4

Os dados são fictícios e as alterações ficam salvas no navegador de quem testa. Histórico de atualizações em [CHANGELOG.md](CHANGELOG.md).

## O que o sistema faz

- **Motos** — cadastro com placa, modelo, ano, km e status (disponível / em uso / em manutenção), com busca por placa ou modelo e filtro por status.
- **Rastreadores GPS** — controle de estoque por modelo e serial, com status (em estoque / instalado / defeito).
- **Instalações** — registro de qual rastreador foi instalado em qual moto, com data e técnico responsável. Ao instalar, o rastreador sai do estoque e a moto passa para "em uso"; ao remover, o rastreador volta ao estoque e a moto volta para "disponível".
- **Manutenção** — histórico por moto (data, serviço, custo e km), com total gasto acumulado.
- **Dashboard** — totais da frota, motos por status, rastreadores em estoque/instalados/com defeito, motos em manutenção e últimas instalações.

## Tecnologias

- **Python 3.12** + **Flask 3** (única dependência)
- **SQLite** (banco criado automaticamente, sem configuração)
- HTML + CSS puro, sem framework front-end

## Como rodar

```bash
# 1. Clone o repositório
git clone https://github.com/deoduran/gestao-frota-motos.git
cd gestao-frota-motos

# 2. Crie e ative o ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Instale a dependência
pip install -r requirements.txt

# 4. Rode a aplicação
flask --app app run --debug
# ou: python app.py
```

Acesse **http://127.0.0.1:5000** no navegador.

Na primeira execução o banco é criado automaticamente com dados de exemplo (6 motos, 6 rastreadores, 2 instalações e 3 manutenções). Para recriar o banco com o seed:

```bash
flask --app app seed
```

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes cobrem: dashboard, cadastro de moto, placa duplicada, busca, instalação de rastreador (com mudança de status), remoção de instalação e registro de manutenção.

## Estrutura

```
gestao-frota-motos/
├── app.py              # Aplicação Flask: rotas, banco e regras
├── requirements.txt    # Única dependência: Flask
├── static/
│   └── style.css       # CSS simples, sem framework
├── templates/          # Páginas HTML (Jinja2)
│   ├── base.html
│   ├── index.html          # Dashboard
│   ├── motos.html
│   ├── moto_form.html
│   ├── moto_detalhe.html   # Detalhe + histórico de manutenção
│   ├── rastreadores.html
│   ├── rastreador_form.html
│   ├── instalacoes.html
│   └── instalacao_form.html
└── tests/
    └── test_app.py     # Testes com unittest + Flask test client
```

## Próximos passos

- [ ] Login simples e perfis (admin / técnico)
- [ ] Relatório de custo de manutenção por moto e por período
- [ ] Alerta de rastreadores em estoque baixo
- [ ] Exportar relatórios em CSV
- [ ] Deploy (Render / Fly.io) com o banco em produção

## Autor

Deraldo — estudante de Análise e Desenvolvimento de Sistemas (UNIFACS), trabalha com controle de frota de motos e instalação de rastreadores GPS. Projeto feito para praticar Python, Flask e SQL e mostrar na prática o problema que resolve no dia a dia.
