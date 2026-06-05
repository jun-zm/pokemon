import "./styles.css";

const app = document.querySelector("#app");

const state = {
  pokemon: [],
  keyword: "",
  isPixelStyle: false,
  activeTooltipCard: null,
  requestId: 0
};

app.innerHTML = `
  <section class="brand" aria-label="图鉴标题">
    <h1>宝可梦图鉴搜索</h1>
  </section>

  <form class="search" id="searchForm">
    <input id="pokemonInput" type="search" autocomplete="off" placeholder="例如：皮卡丘、妙蛙种子、喷火龙">
    <button type="submit">搜索</button>
    <button class="style-toggle" id="styleToggle" type="button" aria-pressed="false">风格切换</button>
  </form>

  <section class="gallery" id="gallery" aria-live="polite"></section>
  <div class="pokemon-tooltip" id="pokemonTooltip" role="tooltip" hidden></div>
`;

const form = document.querySelector("#searchForm");
const input = document.querySelector("#pokemonInput");
const styleToggle = document.querySelector("#styleToggle");
const gallery = document.querySelector("#gallery");
const pokemonTooltip = document.querySelector("#pokemonTooltip");

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    "\"": "&quot;",
    "'": "&#39;"
  }[char]));
}

function compactText(value) {
  return String(value ?? "").trim();
}

function getImageSrc(pokemon) {
  return state.isPixelStyle ? pokemon.images.pixel : pokemon.images.default;
}

function joinList(values) {
  if (!Array.isArray(values)) {
    return compactText(values);
  }

  return values.map(compactText).filter(Boolean).join(", ");
}

function detailRow(label, value) {
  const safeValue = compactText(value) || "-";
  return `<dt>${label}</dt><dd>${escapeHtml(safeValue)}</dd>`;
}

function renderAbilityRows(abilities) {
  const values = Array.isArray(abilities) ? abilities : [abilities];
  const rows = values.map((ability) => {
    if (typeof ability === "string") {
      return {
        name: compactText(ability),
        description: ""
      };
    }

    if (!ability || typeof ability !== "object") {
      return null;
    }

    return {
      name: compactText(ability.name),
      description: compactText(ability.description)
    };
  }).filter((ability) => ability && (ability.name || ability.description));

  if (rows.length === 0) {
    return `<dt>特性</dt><dd>-</dd>`;
  }

  return [
    `<dt>特性</dt><dd></dd>`,
    ...rows.map((ability) => {
      const name = ability.name || "-";
      const description = ability.description || "-";
      return `<dt class="tooltip-ability-name">${escapeHtml(name)}</dt><dd>${escapeHtml(description)}</dd>`;
    })
  ].join("");
}

function renderDescriptions(descriptions) {
  const lines = Array.isArray(descriptions)
    ? descriptions.map(compactText).filter(Boolean)
    : [compactText(descriptions)].filter(Boolean);

  if (lines.length === 0) {
    return "-";
  }

  return `<div class="tooltip-description">${lines.map((line) => `<p>${escapeHtml(line)}</p>`).join("")}</div>`;
}

function createTooltipContent(pokemon) {
  return `
    <div class="tooltip-header">
      <h2 class="tooltip-title">${escapeHtml(pokemon.name)}</h2>
      <span class="tooltip-id">${escapeHtml(pokemon.id)}</span>
    </div>
    <dl class="tooltip-grid">
      ${detailRow("属性", joinList(pokemon.types))}
      ${detailRow("身高", pokemon.height)}
      ${detailRow("分类", pokemon.category)}
      ${detailRow("体重", pokemon.weight)}
      ${renderAbilityRows(pokemon.abilities)}
      <dt>简介</dt><dd>${renderDescriptions(pokemon.descriptions)}</dd>
    </dl>
  `;
}

function createCard(pokemon) {
  return `
    <article class="pokemon-card" data-pokemon-id="${escapeHtml(pokemon.id)}">
      <div class="image-box">
        <img src="${escapeHtml(getImageSrc(pokemon))}" alt="${escapeHtml(pokemon.name)}" loading="lazy">
      </div>
      <div class="pokemon-id">${escapeHtml(pokemon.id)}</div>
      <div class="pokemon-name">${escapeHtml(pokemon.name)}</div>
    </article>
  `;
}

function renderGallery() {
  hidePokemonTooltip();
  gallery.classList.toggle("is-pixel", state.isPixelStyle);

  if (state.pokemon.length === 0) {
    gallery.innerHTML = `<div class="empty">没有找到匹配的图片</div>`;
    return;
  }

  gallery.innerHTML = state.pokemon.map(createCard).join("");
}

async function loadPokemon(keyword = "") {
  const requestId = ++state.requestId;
  state.keyword = keyword;
  gallery.innerHTML = `<div class="empty">加载中...</div>`;

  const query = keyword ? `?q=${encodeURIComponent(keyword)}` : "";
  const response = await fetch(`/api/pokemon${query}`);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  const pokemon = await response.json();
  if (requestId !== state.requestId) {
    return;
  }

  state.pokemon = pokemon;
  renderGallery();
}

function getPokemonFromCard(card) {
  if (!card) {
    return null;
  }

  return state.pokemon.find((pokemon) => pokemon.id === card.dataset.pokemonId) || null;
}

function positionTooltip(event) {
  if (pokemonTooltip.hidden) {
    return;
  }

  const margin = 12;
  const offset = 16;
  const tooltipRect = pokemonTooltip.getBoundingClientRect();
  let left = event.clientX + offset;
  let top = event.clientY + offset;

  if (left + tooltipRect.width > window.innerWidth - margin) {
    left = event.clientX - tooltipRect.width - offset;
  }

  if (top + tooltipRect.height > window.innerHeight - margin) {
    top = event.clientY - tooltipRect.height - offset;
  }

  left = Math.max(margin, Math.min(left, window.innerWidth - tooltipRect.width - margin));
  top = Math.max(margin, Math.min(top, window.innerHeight - tooltipRect.height - margin));
  pokemonTooltip.style.left = `${left}px`;
  pokemonTooltip.style.top = `${top}px`;
}

function showPokemonTooltip(card, event) {
  const pokemon = getPokemonFromCard(card);
  if (!pokemon) {
    return;
  }

  state.activeTooltipCard = card;
  pokemonTooltip.innerHTML = createTooltipContent(pokemon);
  pokemonTooltip.hidden = false;
  pokemonTooltip.classList.add("is-visible");
  positionTooltip(event);
}

function hidePokemonTooltip() {
  state.activeTooltipCard = null;
  pokemonTooltip.classList.remove("is-visible");
  pokemonTooltip.hidden = true;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  loadPokemon(input.value.trim()).catch(showLoadError);
});

input.addEventListener("input", () => {
  loadPokemon(input.value.trim()).catch(showLoadError);
});

styleToggle.addEventListener("click", () => {
  state.isPixelStyle = !state.isPixelStyle;
  styleToggle.setAttribute("aria-pressed", String(state.isPixelStyle));
  renderGallery();
});

gallery.addEventListener("pointerover", (event) => {
  const imageBox = event.target.closest(".image-box");
  if (!imageBox || !gallery.contains(imageBox)) {
    return;
  }

  showPokemonTooltip(imageBox.closest(".pokemon-card"), event);
});

gallery.addEventListener("pointermove", (event) => {
  if (state.activeTooltipCard) {
    positionTooltip(event);
  }
});

gallery.addEventListener("pointerout", (event) => {
  const imageBox = event.target.closest(".image-box");
  if (!imageBox || imageBox.contains(event.relatedTarget)) {
    return;
  }

  hidePokemonTooltip();
});

window.addEventListener("scroll", hidePokemonTooltip, { passive: true });
window.addEventListener("resize", hidePokemonTooltip);

function showLoadError(error) {
  console.error(error);
  gallery.innerHTML = `<div class="empty">数据加载失败，请确认 FastAPI 服务已启动</div>`;
}

loadPokemon().catch(showLoadError);
