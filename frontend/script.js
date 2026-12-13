const form = document.querySelector("#search-form");
const genusInput = document.querySelector("#genus");
const regionInput = document.querySelector("#region");
const resultsSection = document.querySelector("#results-section");
const loading = document.querySelector("#loading");
const errorBox = document.querySelector("#error-box");
const resultsBody = document.querySelector("#results-body");

let lastResults = [];

function setLoading(active) {
  loading.hidden = !active;
  if (active) {
    resultsSection.hidden = true;
    errorBox.hidden = true;
  }
}

function showError(message) {
  errorBox.hidden = false;
  document.querySelector("#error-message").textContent = message;
}

function safeText(value, fallback = "—") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}

function statusClass(status) {
  const value = (status || "").toLowerCase();
  if (!value || value.includes("não informado")) return "unknown";
  return "accepted";
}

function renderRows(taxa) {
  resultsBody.replaceChildren();
  document.querySelector("#empty-state").hidden = taxa.length !== 0;

  for (const taxon of taxa) {
    const row = document.createElement("tr");

    const nameCell = document.createElement("td");
    const name = document.createElement("div");
    name.className = "taxon-name";
    name.textContent = safeText(taxon.scientific_name);
    const sub = document.createElement("div");
    sub.className = "taxon-sub";
    sub.textContent = taxon.bie_enriched ? "Informação complementada pelo BIE" : "Nome obtido no registro de ocorrência";
    nameCell.append(name, sub);

    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status-pill ${statusClass(taxon.taxonomic_status)}`;
    status.textContent = safeText(taxon.taxonomic_status, "Situação não informada");
    statusCell.append(status);

    const countCell = document.createElement("td");
    const count = document.createElement("span");
    count.className = "record-number";
    count.textContent = safeText(taxon.record_count, "0");
    countCell.append(count);

    const guidCell = document.createElement("td");
    const guid = document.createElement("span");
    guid.className = "guid";
    guid.textContent = safeText(taxon.guid);
    guidCell.append(guid);

    const linkCell = document.createElement("td");
    if (taxon.guid) {
      const link = document.createElement("a");
      link.className = "external-link";
      link.href = `https://ala-bie.sibbr.gov.br/ala-bie/species/${encodeURIComponent(taxon.guid)}#names`;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = "Abrir ficha taxonômica no SiBBr";
      link.textContent = "↗";
      linkCell.append(link);
    }

    row.append(nameCell, statusCell, countCell, guidCell, linkCell);
    resultsBody.append(row);
  }
}

function renderResults(data) {
  lastResults = data.taxa || [];
  document.querySelector("#results-title").textContent = `Nomes de ${data.genus}`;
  document.querySelector("#results-subtitle").textContent = `Registros encontrados em ${data.region}`;
  document.querySelector("#species-count").textContent = data.species_count ?? 0;
  document.querySelector("#record-count").textContent = Number(data.total_occurrence_records || 0).toLocaleString("pt-BR");
  document.querySelector("#result-counter").textContent = `${lastResults.length} ${lastResults.length === 1 ? "resultado" : "resultados"}`;
  document.querySelector("#notice-text").textContent = data.notice || "";
  document.querySelector("#updated-at").textContent = `Consulta realizada em ${new Date().toLocaleString("pt-BR")}`;
  renderRows(lastResults);
  resultsSection.hidden = false;
}

async function search() {
  const genus = genusInput.value.trim();
  const region = regionInput.value;
  if (!genus) {
    genusInput.focus();
    return;
  }

  setLoading(true);
  try {
    const params = new URLSearchParams({ genus, region });
    const response = await fetch(`/api/search?${params.toString()}`);
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "O servidor não conseguiu processar a consulta.");
    }
    renderResults(payload);
  } catch (error) {
    showError(error.message || "Verifique sua conexão e tente novamente.");
  } finally {
    setLoading(false);
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  search();
});

document.querySelector("#refresh-button").addEventListener("click", search);
document.querySelector("#dismiss-error").addEventListener("click", () => {
  errorBox.hidden = true;
});

document.querySelector("#export-button").addEventListener("click", () => {
  if (!lastResults.length) return;
  const columns = ["scientific_name", "taxonomic_status", "record_count", "guid", "bie_enriched"];
  const rows = [columns, ...lastResults.map(item => columns.map(key => item[key] ?? ""))];
  const csv = "\uFEFF" + rows.map(row => row.map(value => `"${String(value).replaceAll('"', '""')}"`).join(";")).join("\r\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `sibbr_${genusInput.value.trim()}_${regionInput.value}.csv`;
  anchor.click();
  URL.revokeObjectURL(url);
});

// Consulta inicial para deixar a ferramenta pronta ao abrir.
//search();
