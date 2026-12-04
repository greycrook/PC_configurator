/* PC Configurator — клиентская логика */

const $ = (id) => document.getElementById(id);

const LABELS = {
  cpu: "Процессор",
  gpu: "Видеокарта",
  motherboard: "Материнская плата",
  ram: "Оперативная память",
  cooler: "Кулер",
  power_supply: "Блок питания",
  case: "Корпус",
  sata_ssd: "SATA SSD",
  nvme_ssd: "NVMe SSD",
  hdd: "HDD",
};

function fmt(n) {
  if (n == null) return "—";
  return Number(n).toLocaleString("ru-RU") + " ₽";
}

function specsFor(cat, c) {
  const parts = [];
  switch (cat) {
    case "cpu":
      parts.push(c.cores ? c.cores + " ядер" : null);
      parts.push(c.tdp ? c.tdp + " Вт" : null);
      parts.push(c.socket || null);
      parts.push(c.mem_type ? "DDR" + c.mem_type : null);
      break;
    case "gpu":
      parts.push(c.video_mem_capacity ? c.video_mem_capacity + " ГБ" : null);
      parts.push(c.tdp ? c.tdp + " Вт" : null);
      parts.push(c.mem_bus_width ? c.mem_bus_width + "-bit" : null);
      break;
    case "motherboard":
      parts.push(c.chipset || null);
      parts.push(c.socket || null);
      parts.push(c.form_factor || null);
      parts.push(c.mem_type ? "DDR" + c.mem_type : null);
      break;
    case "ram":
      parts.push(c.total_capacity ? c.total_capacity + " ГБ" : null);
      parts.push(c.module_count ? c.module_count + " мод." : null);
      parts.push(c.frequency ? c.frequency + " МГц" : null);
      parts.push(c.mem_type ? "DDR" + c.mem_type : null);
      break;
    case "cooler":
      parts.push(c.heat_dissipation ? "рассеивает " + c.heat_dissipation + " Вт" : null);
      parts.push(c.rgb ? "RGB" : null);
      parts.push(c.is_liquid_cooling_system ? "СЖО" : null);
      break;
    case "power_supply":
      parts.push(c.power ? c.power + " Вт" : null);
      parts.push(c.standard_80_plus || null);
      parts.push(c.form_factor || null);
      break;
    case "case":
      parts.push(c.form_factor || null);
      parts.push(c.color || null);
      parts.push(c.max_gpu_length ? "GPU до " + c.max_gpu_length + " мм" : null);
      break;
    case "sata_ssd":
    case "nvme_ssd":
    case "hdd":
      parts.push(c.capacity ? c.capacity + " ГБ" : null);
      if (cat === "nvme_ssd") parts.push(c.pci_e_version ? "PCIe " + c.pci_e_version : null);
      parts.push(c.form_factor || null);
      break;
  }
  return parts.filter(Boolean).join(" · ");
}

const ICONS = {
  cpu: "cpu", gpu: "gpu", motherboard: "motherboard", ram: "ram",
  cooler: "cooler", power_supply: "psu", case: "case",
  sata_ssd: "ssd", nvme_ssd: "nvme", hdd: "hdd",
};

function componentCard(cat, comp) {
  const el = document.createElement("div");
  el.className = "comp";
  const specs = specsFor(cat, comp);
  const icon = ICONS[cat] || "cpu";
  el.innerHTML = `
    <div class="icon"><img src="/icons/${icon}.png" alt="${LABELS[cat] || cat}" /></div>
    <div class="info">
      <div class="cat">${LABELS[cat] || cat}</div>
      <div class="name">${escapeHtml(comp.name || "")}</div>
      ${specs ? '<div class="specs">' + escapeHtml(specs) + "</div>" : ""}
    </div>
    <div class="right">
      <span class="price">${fmt(comp.price)}</span>
      ${comp.link ? '<a href="' + escapeHtml(comp.link) + '" target="_blank" rel="noopener">в магазине ↗</a>' : ""}
    </div>
  `;
  return el;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function showSpinner(text) {
  $("spinner-text").textContent = text || "Подбираю…";
  $("spinner").classList.remove("hidden");
}
function hideSpinner() { $("spinner").classList.add("hidden"); }

function showError(msg) {
  const sec = $("result-section");
  sec.classList.remove("hidden");
  $("components").innerHTML = "";
  $("unsatisfied").classList.add("hidden");
  $("result-badge").innerHTML = "";
  $("result-meta").innerHTML = '<div class="error">' + escapeHtml(msg) + "</div>";
}

/* ---------- параметры формы ---------- */

function parseSizes(text) {
  const s = String(text || "").trim();
  if (!s) return [];
  return s.split(/[,\s]+/).map(Number).filter((n) => !Number.isNaN(n) && n > 0);
}

function collectForm() {
  const nvmeSizes = parseSizes($("f-nvme-sizes").value);
  const sataSizes = parseSizes($("f-sata-sizes").value);
  const hddSizes = parseSizes($("f-hdd-sizes").value);
  const nvmeCount = parseInt($("f-nvme-count").value || "0", 10);
  const sataCount = parseInt($("f-sata-count").value || "0", 10);
  const hddCount = parseInt($("f-hdd-count").value || "0", 10);

  if (nvmeCount && nvmeSizes.length !== nvmeCount)
    throw new Error("NVMe: количество объёмов не совпадает с количеством накопителей");
  if (sataCount && sataSizes.length !== sataCount)
    throw new Error("SATA SSD: количество объёмов не совпадает с количеством накопителей");
  if (hddCount && hddSizes.length !== hddCount)
    throw new Error("HDD: количество объёмов не совпадает с количеством накопителей");

  const opt = (id) => {
    const v = $(id).value;
    return v === "" ? null : (id === "f-cpu-brand" || id === "f-case-color" ? v : Number(v));
  };

  return {
    budget: parseInt($("f-budget").value || "0", 10),
    candidate_limit: 5,
    need_gpu: $("f-need-gpu").checked,
    max_case_dimensions: null,
    desired_case_color: opt("f-case-color"),
    cpu_brand: opt("f-cpu-brand"),
    sata_count: sataCount,
    nvme_count: nvmeCount,
    hdd_count: hddCount,
    sata_sizes: sataCount ? sataSizes : [],
    nvme_sizes: nvmeCount ? nvmeSizes : [],
    hdd_sizes: hddCount ? hddSizes : [],
    desired_ram_capacity: opt("f-ram-capacity"),
    desired_ram_module_count: opt("f-ram-modules"),
    desired_ram_tipe: opt("f-ram-type"),
    desired_cpu_cores: opt("f-desired-cores"),
    needed_cpu_cores: opt("f-needed-cores"),
    desired_vram_capacity: opt("f-vram"),
    start_psu_prise: 0,
  };
}

function setForm(p) {
  $("f-budget").value = p.budget ?? 100000;
  $("f-need-gpu").checked = p.need_gpu ?? true;
  $("f-cpu-brand").value = p.cpu_brand || "";
  $("f-desired-cores").value = p.desired_cpu_cores ?? "";
  $("f-needed-cores").value = p.needed_cpu_cores ?? "";
  $("f-vram").value = p.desired_vram_capacity ?? "";
  $("f-ram-capacity").value = p.desired_ram_capacity ?? "";
  $("f-ram-modules").value = p.desired_ram_module_count ?? "";
  $("f-ram-type").value = p.desired_ram_tipe ?? "";
  $("f-case-color").value = p.desired_case_color || "";
  $("f-nvme-count").value = p.nvme_count ?? 1;
  $("f-sata-count").value = p.sata_count ?? 0;
  $("f-hdd-count").value = p.hdd_count ?? 0;
  $("f-nvme-sizes").value = (p.nvme_sizes || []).join(", ");
  $("f-sata-sizes").value = (p.sata_sizes || []).join(", ");
  $("f-hdd-sizes").value = (p.hdd_sizes || []).join(", ");
}

/* ---------- рендер результата ---------- */

function buildSummaryFromResult(result) {
  const c = result.components || {};
  const lines = [];
  const single = [["cpu","Процессор"],["gpu","Видеокарта"],["motherboard","Материнская плата"],
    ["ram","Оперативная память"],["cooler","Кулер"],["power_supply","Блок питания"],["case","Корпус"]];
  for (const [k, label] of single) {
    if (c[k]) lines.push(label + ": " + c[k].name + " — " + c[k].price + " руб.");
  }
  const lists = [["sata_ssd","SATA SSD"],["nvme_ssd","NVMe SSD"],["hdd","HDD"]];
  for (const [k, label] of lists) {
    for (const item of (c[k] || [])) lines.push(label + ": " + item.name + " — " + item.price + " руб.");
  }
  lines.push("Итого: " + result.total_price + " руб.");
  return lines.join("\n");
}

function renderResult(data) {
  const sec = $("result-section");
  sec.classList.remove("hidden");
  const result = data.result;
  const unsatisfied = data.unsatisfied || [];
  const timing = data.timing_ms;

  if (!result) {
    $("result-badge").innerHTML = '<span class="badge over">не найдено</span>';
    $("result-meta").innerHTML =
      "Совместимую сборку под заданные параметры подобрать не удалось. Попробуйте увеличить бюджет или ослабить ограничения.";
    $("components").innerHTML = "";
    $("unsatisfied").classList.add("hidden");
    return;
  }

  const within = result.within_budget;
  $("result-badge").innerHTML = within
    ? '<span class="badge ok">в рамках бюджета</span>'
    : '<span class="badge over">превышает бюджет</span>';

  const budget = result.total_price + result.remaining_budget;
  $("result-meta").innerHTML =
    "Итого: <b>" + fmt(result.total_price) + "</b> · Бюджет: <b>" + fmt(budget) +
    "</b> · Остаток: <b>" + fmt(result.remaining_budget) +
    "</b>" + (timing ? " · подбор за " + (timing / 1000).toFixed(1) + " с" : "");

  // компоненты
  const box = $("components");
  box.innerHTML = "";
  const c = result.components || {};
  for (const cat of ["cpu","gpu","motherboard","ram","cooler","power_supply","case"]) {
    if (c[cat]) box.appendChild(componentCard(cat, c[cat]));
  }
  for (const cat of ["nvme_ssd","sata_ssd","hdd"]) {
    for (const item of (c[cat] || [])) box.appendChild(componentCard(cat, item));
  }

  // невыполненные пожелания
  const unsat = $("unsatisfied");
  if (unsatisfied.length) {
    unsat.classList.remove("hidden");
    unsat.innerHTML =
      '<div class="title">⚠️ Не все пожелания удалось выполнить</div><ul>' +
      unsatisfied.map((u) => "<li>" + escapeHtml(u) + "</li>").join("") +
      "</ul>" +
      '<button id="ai-explain" class="btn btn-ghost">💬 Объяснить с помощью ИИ</button>' +
      '<div id="ai-note"></div>';
    $("ai-explain").addEventListener("click", () => explainUnsatisfied(result));
  } else {
    unsat.classList.add("hidden");
  }
}

async function explainUnsatisfied() {
  const btn = $("ai-explain");
  const note = $("ai-note");
  if (!btn) return;
  btn.disabled = true;
  btn.textContent = "Объясняю…";
  try {
    const resp = await fetch("/api/ai/explain", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        description: $("ai-description").value.trim(),
        unsatisfied: window.__lastUnsatisfied || [],
        build_summary: window.__lastBuildSummary || "",
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "ошибка");
    note.innerHTML = '<div class="ai-note">' + escapeHtml(data.text) + "</div>";
  } catch (e) {
    note.innerHTML = '<div class="error">Не удалось получить пояснение: ' + escapeHtml(e.message) + "</div>";
  } finally {
    btn.textContent = "💬 Объяснить с помощью ИИ";
    btn.disabled = false;
  }
}

/* ---------- действия ---------- */

async function doBuild(params) {
  showSpinner("Подбираю совместимую сборку…");
  try {
    const resp = await fetch("/api/build", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "ошибка сервера");
    window.__lastUnsatisfied = data.unsatisfied || [];
    window.__lastBuildSummary = data.result ? buildSummaryFromResult(data.result) : "";
    renderResult(data);
  } catch (e) {
    showError(e.message || "Не удалось собрать");
  } finally {
    hideSpinner();
  }
}

async function runAI() {
  const desc = $("ai-description").value.trim();
  if (desc.length < 3) {
    showError("Опишите, какой компьютер нужен, — хотя бы парой слов.");
    return;
  }
  showSpinner("Нейросеть анализирует запрос…");
  try {
    const resp = await fetch("/api/ai/extract", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description: desc }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "ошибка нейросети");

    const params = data.params || data;
    setForm(params);
    const sum = $("ai-summary");
    if (data.summary) {
      sum.textContent = "🤖 " + data.summary;
      sum.classList.remove("hidden");
    } else {
      sum.classList.add("hidden");
    }
    await doBuild(collectForm());
  } catch (e) {
    showError(e.message || "Не удалось обработать запрос");
    hideSpinner();
  }
}

/* ---------- инициализация ---------- */

function resetForm() {
  setForm({
    budget: 100000, need_gpu: true, cpu_brand: "", desired_cpu_cores: null,
    needed_cpu_cores: null, desired_vram_capacity: null, desired_ram_capacity: null,
    desired_ram_module_count: null, desired_ram_tipe: null, desired_case_color: "",
    nvme_count: 1, nvme_sizes: [1024], sata_count: 0, sata_sizes: [],
    hdd_count: 0, hdd_sizes: [],
  });
  $("ai-summary").classList.add("hidden");
}

document.addEventListener("DOMContentLoaded", () => {
  resetForm();

  $("build-form").addEventListener("submit", (e) => {
    e.preventDefault();
    try {
      doBuild(collectForm());
    } catch (err) {
      showError(err.message);
    }
  });

  $("ai-run").addEventListener("click", runAI);
  $("ai-clear").addEventListener("click", () => { $("ai-description").value = ""; });

  $("form-reset").addEventListener("click", resetForm);

  $("toggle-form").addEventListener("click", () => {
    const form = $("build-form");
    const hidden = form.classList.toggle("hidden");
    $("toggle-form").textContent = hidden ? "Развернуть" : "Свернуть";
  });

  // показать статистику базы
  fetch("/api/options")
    .then((r) => r.json())
    .then((o) => {
      if (o && o.counts) {
        const total = Object.values(o.counts).reduce((a, b) => a + b, 0);
        document.querySelector(".subtitle").textContent =
          "подбор совместимой сборки · в базе " + total.toLocaleString("ru-RU") + " комплектующих";
      }
    })
    .catch(() => {});
});
