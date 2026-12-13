
from __future__ import annotations

import asyncio
import os
import re
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

# ============================================================
# CONFIGURAÇÕES
# ============================================================

# Endereço da API pública do GBIF.
# Pode ser sobrescrito por uma variável de ambiente.
GBIF_BASE = os.getenv(
    "GBIF_BASE",
    "https://api.gbif.org/v1"
).rstrip("/")

# Configuração das regiões disponíveis.
# No GBIF, o Distrito Federal é filtrado pelo campo stateProvince.
REGIONS = {
    "DF": {
        "country": "BR",
        "stateProvince": "Distrito Federal",
        "name": "Distrito Federal",
    },
    "GO": {
        "country": "BR",
        "stateProvince": "Goiás",
        "name": "Goiás",
    },
     "MG": {
        "country": "BR",
        "stateProvince": "Minas Gerais",
        "name": "Minas Gerais",
    },
     "TO": {
        "country": "BR",
        "stateProvince": "Tocantins",
        "name": "Tocantins",
    }

}

# A API do GBIF aceita no máximo 300 registros por página.
PAGE_SIZE = 300

# Limite de segurança para evitar consultas excessivamente grandes.
MAX_OCCURRENCE_RECORDS = 10_000

# Número máximo de consultas taxonômicas simultâneas.
MAX_CONCURRENT_REQUESTS = 8


app = FastAPI(
    title="Faramea Monitor",
    description=(
        "Consulta de nomes de Faramea com registros de ocorrência "
        "no Distrito Federal, utilizando a API do GBIF."
    ),
    version="2.0.0",
)

app.mount("/static", StaticFiles(directory="frontend"), name="static")


# ============================================================
# PÁGINA INICIAL
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def home():
    from fastapi.responses import FileResponse

    return FileResponse("frontend/index.html")


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def first_value(
    record: dict[str, Any],
    *keys: str,
    default: str = ""
) -> str:
    """
    Retorna o primeiro campo preenchido entre nomes alternativos.

    É útil porque diferentes serviços e respostas taxonômicas
    podem utilizar nomes diferentes para informações equivalentes.
    """

    for key in keys:
        value = record.get(key)

        if value not in (None, ""):
            if isinstance(value, (list, tuple)):
                return str(value[0]) if value else default

            return str(value)

    return default


def extract_records(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Extrai a lista de registros de uma resposta da API.
    """

    results = payload.get("results", [])

    if isinstance(results, list):
        return results

    return []


# ============================================================
# RESOLUÇÃO DO NOME DO GÊNERO NO GBIF
# ============================================================

async def get_genus(
    client: httpx.AsyncClient,
    genus: str
) -> dict[str, Any]:
    """
    Consulta o endpoint species/match para localizar o gênero
    na taxonomia do GBIF.

    Retorna a ficha taxonômica correspondente ao gênero,
    incluindo sua chave taxonômica (usageKey).
    """

    url = f"{GBIF_BASE}/species/match"

    response = await client.get(
        url,
        params={
            "name": genus,
            "rank": "GENUS",
        },
    )

    response.raise_for_status()

    payload = response.json()

    usage_key = payload.get("usageKey")
    rank = payload.get("rank")

    if not usage_key:
        raise HTTPException(
            status_code=404,
            detail=f"O gênero '{genus}' não foi encontrado no GBIF."
        )

    if rank != "GENUS":
        raise HTTPException(
            status_code=404,
            detail=(
                f"O nome '{genus}' foi localizado, mas não foi "
                "reconhecido como um gênero na taxonomia do GBIF."
            )
        )

    return payload


# ============================================================
# BUSCA DE OCORRÊNCIAS
# ============================================================

async def get_occurrences(
    client: httpx.AsyncClient,
    genus_key: int,
    region: dict[str, str]
) -> tuple[list[dict[str, Any]], int, bool]:
    """
    Busca registros de ocorrência associados ao gênero.

    A consulta utiliza:
        genusKey: chave taxonômica do gênero;
        country: código do país;
        stateProvince: unidade administrativa.

    Os resultados são obtidos por paginação.

    Retorna:
        records: registros efetivamente recuperados;
        total: total de registros informado pelo GBIF;
        truncated: indica se o limite de segurança foi atingido.
    """

    url = f"{GBIF_BASE}/occurrence/search"

    records: list[dict[str, Any]] = []
    offset = 0
    total_records = 0

    while offset < MAX_OCCURRENCE_RECORDS:

        remaining = MAX_OCCURRENCE_RECORDS - offset
        current_limit = min(PAGE_SIZE, remaining)

        params = {
            "genusKey": genus_key,
            "country": region["country"],
            "stateProvince": region["stateProvince"],
            "limit": current_limit,
            "offset": offset,
        }

        response = await client.get(
            url,
            params=params
        )

        response.raise_for_status()

        payload = response.json()

        page_records = extract_records(payload)

        total_records = int(
            payload.get("count", len(page_records)) or 0
        )

        if not page_records:
            break

        records.extend(page_records)

        offset += len(page_records)

        # Interrompe quando todos os registros foram recuperados.
        if offset >= total_records:
            break

        # Interrompe caso o GBIF informe que chegou ao final.
        if payload.get("endOfRecords", False):
            break

    truncated = (
        total_records > len(records)
        and len(records) >= MAX_OCCURRENCE_RECORDS
    )

    return records, total_records, truncated


# ============================================================
# DETALHAMENTO TAXONÔMICO
# ============================================================

async def get_taxon_details(
    client: httpx.AsyncClient,
    taxon_key: str | int
) -> dict[str, Any]:
    """
    Consulta a ficha taxonômica de um táxon pelo seu identificador
    no GBIF.

    O endpoint species/{key} fornece informações como:
        scientificName;
        canonicalName;
        rank;
        taxonomicStatus;
        genus;
        family;
        kingdom.
    """

    if not taxon_key:
        return {}

    url = f"{GBIF_BASE}/species/{taxon_key}"

    try:
        response = await client.get(url)

        if response.is_success:
            payload = response.json()

            if isinstance(payload, dict):
                return payload

    except (httpx.HTTPError, ValueError):
        pass

    return {}


# ============================================================
# CONSOLIDAÇÃO DOS REGISTROS
# ============================================================

def group_occurrences(
    occurrences: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Agrupa os registros de ocorrência por táxon aceito.

    Sempre que disponível, utiliza:
        acceptedScientificName;
        acceptedTaxonKey.

    Quando essas informações não estão disponíveis,
    utiliza os dados taxonômicos originais do registro.
    """

    grouped: dict[str, dict[str, Any]] = {}

    for record in occurrences:

        occurrence_name = first_value(
            record,
            "scientificName",
            "verbatimScientificName",
            default=""
        ).strip()

        accepted_name = first_value(
            record,
            "acceptedScientificName",
            default=occurrence_name
        ).strip()

        display_name = accepted_name or occurrence_name

        if not display_name:
            continue

        taxon_key = first_value(
            record,
            "acceptedTaxonKey",
            "taxonKey",
            default=""
        )

        taxonomic_status = first_value(
            record,
            "taxonomicStatus",
            default="Não informado pelo GBIF"
        )

        rank = first_value(
            record,
            "taxonRank",
            default=""
        )

        # A chave taxonômica é preferível ao nome,
        # pois evita agrupar conceitos diferentes com nomes iguais.
        if taxon_key:
            group_key = str(taxon_key)
        else:
            group_key = display_name.casefold()

        if group_key not in grouped:

            grouped[group_key] = {
                "scientific_name": display_name,
                "record_name": occurrence_name,
                "taxon_key": taxon_key,
                "record_count": 0,
                "taxonomic_status": taxonomic_status,
                "rank": rank,
                "source": "GBIF",
            }

        grouped[group_key]["record_count"] += 1

    return list(grouped.values())


# ============================================================
# ENRIQUECIMENTO TAXONÔMICO
# ============================================================

async def enrich_taxon(
    client: httpx.AsyncClient,
    item: dict[str, Any],
    semaphore: asyncio.Semaphore
) -> dict[str, Any]:
    """
    Complementa os dados dos registros de ocorrência
    com informações da ficha taxonômica do GBIF.

    O semáforo limita a quantidade de requisições simultâneas.
    """

    taxon_key = item.get("taxon_key")

    if not taxon_key:
        item["gbif_enriched"] = False
        return item

    async with semaphore:

        detail = await get_taxon_details(
            client,
            taxon_key
        )

    if not detail:
        item["gbif_enriched"] = False
        return item

    item["scientific_name"] = first_value(
        detail,
        "scientificName",
        "canonicalName",
        default=item["scientific_name"]
    )

    item["taxonomic_status"] = first_value(
        detail,
        "taxonomicStatus",
        default=item["taxonomic_status"]
    )

    item["rank"] = first_value(
        detail,
        "rank",
        default=item["rank"]
    )

    item["taxon_key"] = detail.get(
        "key",
        item["taxon_key"]
    )

    # Informações taxonômicas adicionais.
    item["genus"] = first_value(
        detail,
        "genus",
        default=""
    )

    item["family"] = first_value(
        detail,
        "family",
        default=""
    )

    item["order"] = first_value(
        detail,
        "order",
        default=""
    )

    item["kingdom"] = first_value(
        detail,
        "kingdom",
        default=""
    )

    item["gbif_enriched"] = True

    return item


# ============================================================
# ROTAS DA API
# ============================================================

@app.get("/api/health")
async def health():
    """
    Verifica se a aplicação está funcionando e informa
    qual endereço da API externa está sendo utilizado.
    """

    return {
        "status": "ok",
        "taxonomy_source": "GBIF",
        "gbif_base": GBIF_BASE,
    }


@app.get("/api/search")
async def search_genus(
    genus: str = Query(
        ...,
        min_length=2,
        max_length=60
    ),
    region: str = Query(
        "DF",
        pattern="^(DF|GO|MG|TO)$"
    ),
):
    """
    Executa a busca completa de um gênero.

    Etapas:
        1. Valida o nome informado.
        2. Resolve o gênero na taxonomia do GBIF.
        3. Recupera as ocorrências na região selecionada.
        4. Agrupa os registros por táxon.
        5. Enriquece os táxons com informações taxonômicas.
        6. Retorna os resultados em JSON.
    """

    genus = genus.strip()

    # Validação simples do nome científico do gênero.
    if not re.fullmatch(r"[A-Za-zÀ-ÿ-]+", genus):
        raise HTTPException(
            status_code=422,
            detail=(
                "Informe apenas o nome científico do gênero, "
                "sem espaços ou caracteres especiais."
            )
        )

    # Verifica se a região está disponível.
    if region not in REGIONS:
        raise HTTPException(
            status_code=422,
            detail="Região ainda não disponível."
        )

    region_data = REGIONS[region]

    timeout = httpx.Timeout(
        60.0,
        connect=15.0
    )

    headers = {
        "User-Agent": "Faramea-Monitor/2.0 (taxonomic research tool)"
    }

    async with httpx.AsyncClient(
        timeout=timeout,
        headers=headers,
        follow_redirects=True
    ) as client:

        # ----------------------------------------------------
        # 1. Localização do gênero no GBIF
        # ----------------------------------------------------

        try:

            genus_data = await get_genus(
                client,
                genus
            )

        except HTTPException:
            raise

        except httpx.HTTPStatusError as exc:

            raise HTTPException(
                status_code=502,
                detail=(
                    "O serviço taxonômico do GBIF respondeu "
                    f"com HTTP {exc.response.status_code}."
                )
            ) from exc

        except (httpx.HTTPError, ValueError) as exc:

            raise HTTPException(
                status_code=502,
                detail=(
                    "Não foi possível acessar o serviço "
                    "taxonômico do GBIF."
                )
            ) from exc

        genus_key = genus_data["usageKey"]

        # ----------------------------------------------------
        # 2. Busca de ocorrências na região
        # ----------------------------------------------------

        try:

            occurrences, total_records, truncated = (
                await get_occurrences(
                    client,
                    genus_key,
                    region_data
                )
            )

        except httpx.HTTPStatusError as exc:

            raise HTTPException(
                status_code=502,
                detail=(
                    "O serviço de ocorrências do GBIF respondeu "
                    f"com HTTP {exc.response.status_code}."
                )
            ) from exc

        except (httpx.HTTPError, ValueError) as exc:

            raise HTTPException(
                status_code=502,
                detail=(
                    "Não foi possível acessar o serviço "
                    "de ocorrências do GBIF."
                )
            ) from exc

        # ----------------------------------------------------
        # 3. Agrupamento dos registros
        # ----------------------------------------------------

        taxa = group_occurrences(occurrences)

        # ----------------------------------------------------
        # 4. Enriquecimento taxonômico
        # ----------------------------------------------------

        semaphore = asyncio.Semaphore(
            MAX_CONCURRENT_REQUESTS
        )

        tasks = [
            enrich_taxon(
                client,
                item,
                semaphore
            )
            for item in taxa
        ]

        taxa = await asyncio.gather(*tasks)

        # Ordena alfabeticamente os resultados.
        taxa.sort(
            key=lambda item: item["scientific_name"].casefold()
        )

    # --------------------------------------------------------
    # 5. Resposta final
    # --------------------------------------------------------

    return {
        "genus": genus,
        "genus_key": genus_key,
        "genus_scientific_name": genus_data.get(
            "scientificName",
            genus
        ),
        "genus_taxonomic_status": genus_data.get(
            "status",
            ""
        ),
        "region": region_data["name"],
        "region_code": region,

        "total_occurrence_records": total_records,

        "records_analyzed": len(occurrences),

        "species_count": len(taxa),

        "results_returned": len(occurrences),

        "truncated": truncated,

        "taxa": taxa,

        "source": {
            "taxonomy": f"{GBIF_BASE}/species",
            "occurrences": f"{GBIF_BASE}/occurrence/search",
        },

        "notice": (
            "A lista representa os táxons encontrados nos registros "
            "de ocorrência do GBIF para a região selecionada. "
            "O agrupamento utiliza preferencialmente as chaves "
            "taxonômicas e os nomes aceitos fornecidos pelo GBIF. "
            "A classificação e o status taxonômico refletem a "
            "taxonomia utilizada pelo GBIF e não constituem, "
            "isoladamente, uma revisão nomenclatural. "
            "Confira as fontes originais antes de publicar "
            "uma revisão taxonômica."
        ),

        "pagination_notice": (
            "O limite máximo de registros analisados foi atingido. "
            "A lista de táxons pode estar incompleta."
            if truncated
            else ""
        ),
    }
