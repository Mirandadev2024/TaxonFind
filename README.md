# TaxonFind

Aplicação web desenvolvida em Python/FastAPI para consulta de informações taxonômicas e registros de ocorrência de diferentes táxons nos estados de Minas Gerais (MG), Goiás (GO), Tocantins (TO) e Distrito Federal (DF), correspondentes à Região 04 do Sistema CFBio/CRBios.

A aplicação utiliza a API do **GBIF (Global Biodiversity Information Facility)** para recuperar registros de ocorrência e complementar as informações taxonômicas dos organismos consultados.

## O que faz

- Recebe o nome de um táxon para consulta por meio do frontend.
- Consulta registros de ocorrência disponibilizados pelo GBIF.
- Filtra os registros de acordo com a região geográfica selecionada (MG, DF, GO ou TO).
- Agrupa os registros por nome científico, priorizando a identificação taxonômica aceita quando essa informação está disponível.
- Complementa os resultados com informações taxonômicas fornecidas pelo GBIF.
- Exibe os resultados em uma tabela no navegador.
- Permite exportar os resultados em formato CSV.

O sistema foi desenvolvido para permitir consultas a diferentes grupos taxonômicos, não se restringindo a um gênero ou família botânica específica.

## Requisitos

- Python 3.10 ou superior.
- Acesso à internet para consultar a API do GBIF.
- Navegador web atualizado.

## Instalação no Windows (CMD)

```bat
cd diretorio
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Abra no navegador:

http://127.0.0.1:8000

## Instalação no Linux

```bash
cd diretorio
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Abra no navegador:

http://127.0.0.1:8000

## Rotas

- `GET /` — interface web.
- `GET /api/health` — estado do backend e configurações da API externa.
- `GET /api/search` — consulta taxonômica e registros de ocorrência, conforme o táxon e a região selecionados.
- `GET /docs` — documentação interativa gerada pelo FastAPI.

## Serviço externo

**GBIF — Global Biodiversity Information Facility**

- Portal oficial: https://www.gbif.org/
- Documentação da API: https://techdocs.gbif.org/en/openapi/
- Endereço-base da API: `https://api.gbif.org/v1`

Entre os endpoints utilizados estão:

- `/species/match` — identificação e correspondência de nomes científicos com os registros taxonômicos do GBIF.
- `/occurrence/search` — consulta de registros de ocorrência.
- `/species/{KEY}` — recuperação de informações taxonômicas associadas a uma chave de identificação.

A integração utiliza requisições HTTP para recuperar e processar os dados disponibilizados pelo serviço externo.

O endereço-base da API pode ser configurado por meio de variável de ambiente (`GBIF_BASE`), permitindo maior flexibilidade na configuração do serviço.

## Limitações e interpretação dos resultados

O TaxonFind é uma ferramenta de consulta e exploração de dados taxonômicos e de ocorrência, não uma auditoria nomenclatural ou um inventário florístico exaustivo.

É importante considerar que:

1. **Dependência de registros de ocorrência:** a recuperação de táxons depende da existência de registros disponíveis no GBIF que atendam aos critérios da consulta. A ausência de um táxon nos resultados não significa necessariamente que ele não ocorra na região pesquisada.

2. **Limite de registros:** a aplicação estabelece um limite máximo de registros recuperados por consulta, definido pela constante `MAX_RECORDS`. Esse limite funciona como uma proteção contra consultas excessivamente grandes e consumo elevado de recursos. Entretanto, pode afetar a abrangência dos resultados quando a quantidade de registros disponíveis ultrapassa o teto configurado. Portanto, os resultados não devem ser considerados necessariamente exaustivos, ao menos que `MAX_RECORDS` seja devidamente calibrada.

3. **Qualidade dos dados:** os registros de ocorrência e as informações taxonômicas são provenientes de bases externas e podem apresentar inconsistências, identificações incorretas, sinonímias ou informações incompletas.

4. **Situação taxonômica:** a classificação e a aceitação dos nomes seguem as informações disponibilizadas pelo GBIF. Essas informações devem ser confrontadas com fontes taxonômicas especializadas quando utilizadas em trabalhos científicos, relatórios técnicos ou atualizações de listas florísticas e faunísticas.

5. **Cobertura geográfica:** a disponibilidade e a qualidade dos registros variam entre regiões e grupos taxonômicos. Diferenças na padronização dos campos geográficos das bases de origem também podem influenciar os resultados.

## Atualização e manutenção da API

O GBIF pode modificar seus serviços, endpoints, parâmetros de consulta e estruturas de resposta. Além disso, determinados serviços ou versões de endpoints podem ser classificados como *deprecated* (depreciados), indicando que deixaram de ser recomendados e podem ser substituídos ou descontinuados futuramente.

**É responsabilidade do usuário verificar periodicamente a documentação oficial do GBIF e conferir se os endpoints utilizados pela aplicação continuam ativos, atualizados e não foram depreciados.**

O funcionamento atual de um endpoint não garante sua disponibilidade ou compatibilidade futura.

Antes de utilizar os resultados em publicações científicas, relatórios técnicos ou decisões de gestão ambiental, recomenda-se verificar a documentação do serviço, consultar as fontes originais e validar os dados efetivamente retornados pela API.

## Adaptabilidade do código

Embora a implementação atual utilize o GBIF como fonte de dados, a arquitetura do projeto pode ser adaptada para integrar outras APIs e serviços de informação sobre biodiversidade.

A substituição ou inclusão de outras fontes depende principalmente da adaptação dos módulos responsáveis pelas requisições HTTP, interpretação das respostas JSON, identificação taxonômica e padronização dos campos retornados.

Isso permite que o TaxonFind evolua para integrar diferentes bases de dados, comparar informações taxonômicas e ampliar suas possibilidades de consulta.

## Possíveis melhorias futuras

1. Integração com outras bases de dados taxonômicos e de ocorrência.
2. Comparação de informações taxonômicas entre diferentes serviços.
3. Implementação de histórico local de consultas e comparação temporal.
4. Ampliação dos filtros geográficos e temporais.
5. Identificação automatizada de alterações nomenclaturais, sinonímias e mudanças de status taxonômico.
6. Implementação de mecanismos de cache e otimização das consultas.
7. Aprimoramento do tratamento de erros, limites de requisição e disponibilidade dos serviços externos.

---

**TaxonFind** — Ferramenta de consulta e exploração de dados taxonômicos e de biodiversidade.