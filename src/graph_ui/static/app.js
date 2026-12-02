"use strict";

const $ = (id) => document.getElementById(id);
const state = { status: null, topics: [], topicOffset: 0, ontology: null, topicRequest: 0 };
const errors = {
  sdk_acquisition_unverified: "SDK acquisition is not verified. Live Azure reads are blocked by package policy.",
  graph_topics_not_configured: "No topic index is configured. Bind an existing plugin-prepared topic index.",
  graph_ontology_file_unavailable: "The local ontology file is unavailable. Check config/ontology.json.",
  graph_ontology_file_invalid: "The local ontology file is not valid JSON. Check config/ontology.json.",
  graph_topic_members_not_configured: "Topic membership is not configured on the content index.",
  graph_busy: "The explorer is busy. Wait for the current requests, then retry.",
  graph_authorization_failed: "Azure denied this read. Check permissions on the configured Search resources.",
  graph_authentication_failed: "Azure authentication failed. Check your trusted-shell credential configuration.",
  graph_resource_missing: "The configured Search resource was not found.",
  graph_service_error: "Search could not complete this request. Check index bindings and service availability.",
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function errorText(error) {
  return errors[error.message] || error.message;
}

async function api(path, body) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 75000);
  try {
    const response = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
    return data;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Request timed out. No automatic retry was made.");
    if (error instanceof TypeError) throw new Error("Unable to reach the local explorer server.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function rawDetails(title, data) {
  const details = element("details");
  details.append(element("summary", title), element("pre", JSON.stringify(data, null, 2)));
  return details;
}

function entries(container, rows) {
  if (!rows.length) container.append(element("p", "No matching entries.", "muted"));
  for (const row of rows) {
    const article = element("article", undefined, "entry");
    article.append(element("h3", row.title), element("span", row.id, "entry-id"),
      element("p", row.content), rawDetails("Entry data", row));
    container.append(article);
  }
}

function readableResponse(container, response) {
  // Preserve the full SDK result, including references, activity and diagnostics.
  const messages = response.response;
  if (Array.isArray(messages)) {
    for (const message of messages) {
      for (const content of message.content || []) {
        if (typeof content.text === "string") container.append(element("pre", content.text));
      }
    }
  }
  const references = response.references;
  if (Array.isArray(references) && references.length) {
    container.append(element("h3", `${references.length} source references`));
    for (const reference of references) container.append(rawDetails("Source reference", reference));
  }
  container.append(rawDetails("Complete retrieval result / activity", response));
  if (!Array.isArray(messages) || !messages.length) {
    container.prepend(element("p", "Inspect the structured retrieval result below.", "muted"));
    container.querySelector("details:last-child").open = true;
  }
}

async function resultPage(card, method, query, offset = 0, topic = null) {
  const content = element("div");
  card.append(content);
  content.append(element("p", "Retrieving...", "muted"));
  try {
    const data = await api("/api/search", { method, query, offset, ...(topic ? { topic } : {}) });
    content.replaceChildren();
    if (data.entries) {
      entries(content, data.entries);
      if (data.has_more && offset < 10000) {
        const more = element("button", "Load more entries");
        more.type = "button";
        more.addEventListener("click", () => {
          more.remove();
          void resultPage(card, method, query, offset + 100, topic);
        });
        content.append(more);
      } else if (data.has_more) {
        content.append(element("p", "Browsing limit reached. Refine the query.", "muted"));
      }
    } else {
      readableResponse(content, data.response);
    }
  } catch (error) {
    content.replaceChildren(element("p", errorText(error), "error"));
  }
}

async function runQuery(event) {
  event.preventDefault();
  const query = $("query").value.trim();
  const methods = [...$("methods").querySelectorAll("input:checked")].map((input) => input.value);
  if (!query || !methods.length) {
    $("query-status").textContent = "Enter a query and select at least one available method.";
    return;
  }
  $("run-query").disabled = true;
  $("results").replaceChildren();
  $("query-status").textContent = "Retrieving selected methods...";
  try {
    await Promise.all(methods.map((method) => {
      const card = element("section", undefined, "panel");
      card.append(element("h2", state.status.methods.find((item) => item.id === method).label));
      $("results").append(card);
      return resultPage(card, method, query);
    }));
    $("query-status").textContent = "Requests finished. Each result shows any retrieval error independently.";
  } finally {
    $("run-query").disabled = false;
  }
}

function topicTree() {
  const filter = $("topic-filter").value.toLowerCase().trim();
  const byId = new Map(state.topics.map((topic) => [topic.id, topic]));
  const visible = new Set();
  for (const topic of state.topics) {
    if (!filter || `${topic.title} ${topic.description}`.toLowerCase().includes(filter)) {
      let current = topic;
      const visited = new Set();
      while (current && !visited.has(current.id)) {
        visible.add(current.id);
        visited.add(current.id);
        current = byId.get(current.parent);
      }
    }
  }
  const children = new Map();
  for (const topic of state.topics.filter((item) => visible.has(item.id))) {
    const parent = byId.has(topic.parent) ? topic.parent : null;
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(topic);
  }
  const oldOpen = new Set([...$("topic-tree").querySelectorAll("details[open]")]
    .map((details) => details.dataset.id));
  function build(parent, depth = 0) {
    const group = element("div");
    for (const topic of children.get(parent) || []) {
      const details = element("details", undefined, "topic");
      details.dataset.id = topic.id;
      details.open = Boolean(filter) || oldOpen.has(topic.id);
      const summary = element("summary");
      const button = element("button", topic.title);
      button.type = "button";
      button.append(element("span", `${topic.size} members / L${topic.level}`, "topic-size"),
        element("span", topic.description, "topic-description"));
      button.addEventListener("click", (event) => {
        event.preventDefault();
        details.open = !details.open;
        void topicDetails(topic);
      });
      summary.append(button);
      details.append(summary);
      if (depth < state.topics.length) details.append(build(topic.id, depth + 1));
      group.append(details);
    }
    return group;
  }
  $("topic-tree").replaceChildren(build(null));
  if (!visible.size) $("topic-tree").append(element("p", "No topics match this filter.", "muted"));
}

async function topicDetails(topic) {
  const requestId = ++state.topicRequest;
  const panel = $("topic-details");
  panel.replaceChildren(element("h2", topic.title), element("p", topic.description),
    element("p", `Level ${topic.level} / ${topic.size} members`, "muted"),
    rawDetails("Topic data", topic));
  if (!state.status.topic_members) {
    panel.append(element("p", "Entry membership is not configured for this topic index.", "muted"));
    return;
  }
  const content = element("div");
  panel.append(content);
  await resultPage(content, "content", "*", 0, topic.id);
  if (requestId !== state.topicRequest) content.remove();
}

async function loadTopics(append = false) {
  $("reload-topics").disabled = true;
  $("more-topics").disabled = true;
  $("topic-status").textContent = "Loading topics...";
  $("topic-status").className = "muted";
  try {
    const offset = append ? state.topicOffset + 100 : 0;
    const data = await api(`/api/topics?offset=${offset}`);
    const topics = append ? [...state.topics, ...data.topics] : data.topics;
    const byId = new Map(topics.map((topic) => [topic.id, topic]));
    if (byId.size !== topics.length) throw new Error("Duplicate topics returned. Reload the topic index.");
    for (const topic of topics) {
      let current = topic;
      const seen = new Set();
      while (current) {
        if (seen.has(current.id)) throw new Error("The topic hierarchy contains a cycle.");
        seen.add(current.id);
        current = byId.get(current.parent);
      }
    }
    state.topics = topics;
    state.topicOffset = offset;
    topicTree();
    const incomplete = topics.some((topic) => topic.parent && !byId.has(topic.parent));
    $("topic-status").textContent = `${topics.length} topics loaded${data.has_more ? " / more available" : ""}` +
      (incomplete ? " / some parents are outside the loaded pages" : "");
    $("more-topics").hidden = !data.has_more || offset >= 10000;
    if (data.has_more && offset >= 10000) $("topic-status").textContent += " / browsing limit reached";
  } catch (error) {
    $("topic-status").textContent = errorText(error);
    $("topic-status").className = "error";
    if (!append) {
      state.topics = [];
      $("topic-tree").replaceChildren();
      $("more-topics").hidden = true;
      $("topic-details").replaceChildren(element("h2", "Topic details"),
        element("p", "No current topic data is available.", "muted"));
    }
  } finally {
    $("reload-topics").disabled = false;
    $("more-topics").disabled = false;
  }
}

const SVG_NS = "http://www.w3.org/2000/svg";
let graphBounds = [0, 0, 1000, 600];
let viewBox = [...graphBounds];
function svgElement(tag, attributes, text) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  if (text !== undefined) node.textContent = text;
  return node;
}
function setViewBox() { $("ontology-svg").setAttribute("viewBox", viewBox.join(" ")); }
function zoom(factor) {
  const width = viewBox[2] * factor;
  if (width < graphBounds[2] * 0.12 || width > graphBounds[2] * 5) return;
  viewBox = [viewBox[0] + (viewBox[2] - width) / 2,
    viewBox[1] + (viewBox[3] - viewBox[3] * factor) / 2, width, viewBox[3] * factor];
  setViewBox();
}
function fitGraph() { viewBox = [...graphBounds]; setViewBox(); }

function typeDetails(item, target) {
  $("ontology-svg").querySelectorAll(".selected").forEach((node) => node.classList.remove("selected"));
  target.classList.add("selected");
  const panel = $("type-details");
  panel.replaceChildren(element("h2", item.label), element("p", item.kind, "badge"),
    element("p", typeof item.description === "string" ? item.description :
      JSON.stringify(item.description)), element("p", item.id, "muted"));
  if (item.source) {
    const names = new Map(state.ontology.nodes.map((node) => [node.id, node.label]));
    panel.append(element("p", `${names.get(item.source)} -> ${names.get(item.target)}`));
  }
  panel.append(rawDetails("JSON-LD definition", item.definition));
  panel.querySelector("details").open = true;
}

function drawOntology() {
  if (!state.ontology) return;
  const svg = $("ontology-svg");
  const filter = $("ontology-filter").value.toLowerCase().trim();
  const graph = state.ontology;
  const matching = new Set(graph.nodes.filter((node) =>
    `${node.label} ${node.id}`.toLowerCase().includes(filter)).map((node) => node.id));
  const edges = graph.edges.filter((edge) => !filter || matching.has(edge.source) ||
    matching.has(edge.target) || `${edge.label} ${edge.id}`.toLowerCase().includes(filter));
  const visible = new Set([...matching, ...edges.flatMap((edge) => [edge.source, edge.target])]);
  const nodes = graph.nodes.filter((node) => visible.has(node.id));
  svg.replaceChildren(svgElement("title", {}, "Ontology types and directed relationships"));
  const defs = svgElement("defs", {});
  const marker = svgElement("marker", {
    id: "arrow", viewBox: "0 0 10 10", refX: 10, refY: 5, markerWidth: 7, markerHeight: 7,
    orient: "auto-start-reverse",
  });
  marker.append(svgElement("path", { d: "M 0 0 L 10 5 L 0 10 z", class: "arrow" }));
  defs.append(marker); svg.append(defs);
  if (!nodes.length) {
    svg.append(svgElement("text", { x: 40, y: 60, class: "graph-node" }, "No matching types."));
    $("ontology-status").textContent = "No matching types or relationships.";
    return;
  }
  const incoming = new Set(edges.map((edge) => edge.target));
  const outgoing = new Set(edges.map((edge) => edge.source));
  const columns = [[], [], []];
  for (const node of nodes) {
    const column = node.kind === "literal" || !outgoing.has(node.id) ? 2 :
      !incoming.has(node.id) ? 0 :
        columns.reduce((smallest, current, index) =>
          current.length < columns[smallest].length ? index : smallest, 0);
    columns[column].push(node);
  }
  const positions = new Map();
  columns.forEach((column, x) => column.forEach((node, y) =>
    positions.set(node.id, { x: 80 + x * 360, y: 100 + y * 160 })));
  const points = [...positions.values()];
  graphBounds = [0, 0, Math.max(...points.map((point) => point.x)) + 280,
    Math.max(...points.map((point) => point.y)) + 140];
  const parallel = new Map();
  function selectable(group, item) {
    group.setAttribute("tabindex", "0");
    group.setAttribute("role", "button");
    group.setAttribute("aria-label", item.label);
    group.addEventListener("click", () => typeDetails(item, group));
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault(); typeDetails(item, group);
      }
    });
  }
  for (const edge of edges) {
    const start = positions.get(edge.source), end = positions.get(edge.target);
    const pair = JSON.stringify([edge.source, edge.target]);
    const lane = parallel.get(pair) || 0;
    parallel.set(pair, lane + 1);
    const group = svgElement("g", { class: "graph-edge" });
    let path, labelX, labelY;
    if (edge.source === edge.target) {
      const height = 50 + lane * 32;
      path = `M ${start.x + 40} ${start.y} C ${start.x - 20} ${start.y - height}, ` +
        `${start.x + 220} ${start.y - height}, ${start.x + 160} ${start.y}`;
      labelX = start.x + 100; labelY = start.y - height * 0.75 - 6;
    } else {
      const right = end.x >= start.x;
      const x1 = start.x + (right ? 200 : 0), x2 = end.x + (right ? 0 : 200);
      const bend = 70 + lane * 36;
      const direction = right ? 1 : -1;
      path = `M ${x1} ${start.y + 28} C ${x1 + direction * bend} ${start.y + 28 - lane * 20}, ` +
        `${x2 - direction * bend} ${end.y + 28 - lane * 20}, ${x2} ${end.y + 28}`;
      labelX = (x1 + x2) / 2; labelY = (start.y + end.y) / 2 + 20 - lane * 20;
    }
    group.append(svgElement("path", { d: path, "marker-end": "url(#arrow)" }),
      svgElement("text", { x: labelX, y: labelY, "text-anchor": "middle" }, edge.label));
    selectable(group, edge); svg.append(group);
  }
  for (const node of nodes) {
    const position = positions.get(node.id);
    const group = svgElement("g", { class: "graph-node", transform: `translate(${position.x},${position.y})` });
    group.append(svgElement("rect", { width: 200, height: 56, rx: 10 }),
      svgElement("text", { x: 12, y: 17, class: "kind" }, node.kind.toUpperCase()),
      svgElement("text", { x: 12, y: 39 }, node.label.length > 24 ? node.label.slice(0, 21) + "..." : node.label),
      svgElement("title", {}, node.label));
    selectable(group, node); svg.append(group);
  }
  $("ontology-status").textContent = `${nodes.length} node types / ${edges.length} directed edge types / column layout / source: ${graph.source}`;
  fitGraph();
}

async function loadOntology() {
  $("reload-ontology").disabled = true;
  $("ontology-status").textContent = "Loading ontology...";
  $("ontology-status").className = "muted";
  $("type-details").replaceChildren(element("h2", "Type details"),
    element("p", "Select a node or directed edge to inspect its definition.", "muted"));
  try {
    state.ontology = await api("/api/ontology");
    drawOntology();
  } catch (error) {
    state.ontology = null;
    $("ontology-svg").replaceChildren();
    $("ontology-status").textContent = errorText(error);
    $("ontology-status").className = "error";
  } finally {
    $("reload-ontology").disabled = false;
  }
}

function tabFromPath() {
  return location.pathname === "/topics" ? "topics" : location.pathname === "/ontology" ? "ontology" : "search";
}
function showTab(tab) {
  for (const name of ["search", "topics", "ontology"]) $(name + "-view").hidden = name !== tab;
  document.querySelectorAll("[data-tab]").forEach((link) => {
    if (link.dataset.tab === tab) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (tab === "topics" && !state.topics.length) void loadTopics();
  if (tab === "ontology" && !state.ontology) void loadOntology();
}

async function initialize() {
  try {
    state.status = await api("/api/status");
    $("mode").textContent = state.status.mode === "demo" ? "Demo / fictional data" :
      `${state.status.mode} / ${state.status.api_version}`;
    $("notice").textContent = state.status.mode === "demo" ?
      "Explicit demo: fictional entries and topics. The ontology is the local enterprise collaboration definition in config/ontology.json, not an extracted graph. No Azure calls." :
      state.status.mode === "unconfigured" ?
      "The local enterprise collaboration ontology is available. No Search resources are bound for retrieval; live reads require configured resources and SDK admission." :
      "Live read-only retrieval can incur Search/model costs. The ontology viewer shows the local scenario definition, not the deployed graph schema. Do not expose this listener outside loopback.";
    for (const [index, method] of state.status.methods.entries()) {
      const label = element("label");
      const input = element("input");
      input.type = "checkbox"; input.value = method.id; input.checked = index === 0;
      label.append(input, document.createTextNode(method.label));
      $("methods").append(label);
    }
    if (!state.status.methods.length) $("methods").append(element("p", "No retrieval methods configured.", "muted"));
    $("run-query").disabled = !state.status.methods.length;
    showTab(tabFromPath());
  } catch (error) {
    $("mode").textContent = "Unavailable";
    $("notice").textContent = errorText(error);
    $("run-query").disabled = true;
  }
}

$("query-form").addEventListener("submit", runQuery);
$("theme").addEventListener("click", () => {
  document.documentElement.dataset.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
});
document.querySelectorAll("[data-tab]").forEach((link) => link.addEventListener("click", (event) => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  history.pushState(null, "", link.getAttribute("href") + location.search);
  showTab(link.dataset.tab);
}));
window.addEventListener("popstate", () => showTab(tabFromPath()));
$("topic-filter").addEventListener("input", topicTree);
$("expand-topics").addEventListener("click", () => {
  $("topic-tree").querySelectorAll("details").forEach((details) => { details.open = true; });
});
$("collapse-topics").addEventListener("click", () => {
  $("topic-tree").querySelectorAll("details").forEach((details) => { details.open = false; });
});
$("reload-topics").addEventListener("click", () => void loadTopics());
$("more-topics").addEventListener("click", () => void loadTopics(true));
$("ontology-filter").addEventListener("input", drawOntology);
$("reload-ontology").addEventListener("click", () => void loadOntology());
$("zoom-in").addEventListener("click", () => zoom(0.8));
$("zoom-out").addEventListener("click", () => zoom(1.25));
$("fit-graph").addEventListener("click", fitGraph);
let drag = null;
$("ontology-svg").addEventListener("pointerdown", (event) => {
  if (event.target.closest(".graph-node, .graph-edge")) return;
  drag = { x: event.clientX, y: event.clientY, box: [...viewBox] };
  $("ontology-svg").setPointerCapture(event.pointerId);
});
$("ontology-svg").addEventListener("pointermove", (event) => {
  if (!drag) return;
  const matrix = $("ontology-svg").getScreenCTM();
  if (!matrix) return;
  const scale = matrix.a;
  viewBox = [drag.box[0] - (event.clientX - drag.x) / scale,
    drag.box[1] - (event.clientY - drag.y) / scale, drag.box[2], drag.box[3]];
  setViewBox();
});
$("ontology-svg").addEventListener("pointerup", () => { drag = null; });
$("ontology-svg").addEventListener("pointercancel", () => { drag = null; });
void initialize();
