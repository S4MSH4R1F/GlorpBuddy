// The page logic. It talks to the Flask routes in app.py using fetch().

const $ = (selector) => document.querySelector(selector);
const dialog = $("#entry-dialog");
const form = $("#entry-form");
const field = form.elements;

let categories = [];
const hidden = new Set(); // ids of the categories that are unticked
let editingId = null;     // the entry open in the dialog, or null for a new one
let calendar;
let chart;

// ---------- helpers ----------

async function api(path, method = "GET", body) {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
  });
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

// Date -> "2027-01-27T14:00:00" in local time (toISOString would convert to UTC).
function toLocal(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

// Black or white text, whichever is easier to read on the category's color.
function textColorOn(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179 ? "#000000" : "#ffffff";
}

const rangeQuery = (start, end) =>
  new URLSearchParams({ start: toLocal(start), end: toLocal(end) });

// ---------- calendar ----------

async function loadEvents(info) {
  const entries = await api(`/api/entries?${rangeQuery(info.start, info.end)}`);
  return entries
    .filter((entry) => !hidden.has(entry.category_id))
    .map((entry) => ({
      id: entry.id,
      title: entry.title,
      start: entry.start,
      end: entry.end,
      color: entry.color,
      textColor: textColorOn(entry.color),
      extendedProps: { categoryId: entry.category_id },
    }));
}

// Runs after an entry is dragged or resized.
async function saveMove(info) {
  try {
    await api(`/api/entries/${info.event.id}`, "PATCH", {
      start: toLocal(info.event.start),
      end: toLocal(info.event.end),
    });
    await refreshStats();
  } catch (error) {
    info.revert();
    alert(error.message);
  }
}

function buildCalendar() {
  calendar = new FullCalendar.Calendar($("#calendar"), {
    initialView: "dayGridMonth",
    height: "auto",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "multiMonthYear,dayGridMonth,timeGridWeek,timeGridDay",
    },
    buttonText: { today: "Today", year: "Year", month: "Month", week: "Week", day: "Day" },
    allDaySlot: false,
    scrollTime: "08:00:00",
    nowIndicator: true,
    dayMaxEvents: 3,
    eventDisplay: "block",
    selectable: true,
    editable: true,
    events: loadEvents,
    datesSet: () => refreshStats(), // flipping to a new month/week also updates the chart
    select: ({ start, end, allDay }) => {
      if (allDay) {
        // Clicked a day in month view: suggest 9 AM for one hour.
        start = new Date(start);
        start.setHours(9);
        end = new Date(start.getTime() + 3600000);
      }
      openDialog({ start, end });
    },
    eventClick: ({ event }) => openDialog({
      id: event.id,
      title: event.title,
      start: event.start,
      end: event.end,
      categoryId: event.extendedProps.categoryId,
    }),
    eventDrop: saveMove,
    eventResize: saveMove,
  });
  calendar.render();
}

// ---------- add / edit dialog ----------

function openDialog({ id = null, title = "", start, end, categoryId }) {
  editingId = id;
  field.category_id.replaceChildren(...categories.map((c) => new Option(c.name, c.id)));
  field.title.value = title;
  if (categoryId) field.category_id.value = categoryId;
  [field.date.value, field.time.value] = [toLocal(start).slice(0, 10), toLocal(start).slice(11, 16)];
  field.hours.value = Math.round(((end - start) / 3600000) * 100) / 100;
  $("#entry-heading").textContent = id ? "Edit time" : "Add time";
  $("#delete-entry").hidden = !id;
  $("#entry-error").textContent = "";
  dialog.showModal();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const start = new Date(`${field.date.value}T${field.time.value}`);
  const minutes = Math.round(Number(field.hours.value) * 60);
  const body = {
    title: field.title.value,
    category_id: Number(field.category_id.value),
    start: toLocal(start),
    end: toLocal(new Date(start.getTime() + minutes * 60000)),
  };
  try {
    if (editingId) await api(`/api/entries/${editingId}`, "PATCH", body);
    else await api("/api/entries", "POST", body);
    dialog.close();
    refreshAll();
  } catch (error) {
    $("#entry-error").textContent = error.message;
  }
});

$("#delete-entry").addEventListener("click", async () => {
  if (!confirm("Delete this entry?")) return;
  try {
    await api(`/api/entries/${editingId}`, "DELETE");
    dialog.close();
    refreshAll();
  } catch (error) {
    $("#entry-error").textContent = error.message;
  }
});

$("#cancel-entry").addEventListener("click", () => dialog.close());

$("#add-entry").addEventListener("click", () => {
  const start = new Date();
  start.setMinutes(0, 0, 0);
  openDialog({ start, end: new Date(start.getTime() + 3600000) });
});

// ---------- categories and chart ----------

function drawCategories(stats) {
  $("#categories").replaceChildren(...stats.map((category) => {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = !hidden.has(category.id);
    box.addEventListener("change", () => {
      if (box.checked) hidden.delete(category.id);
      else hidden.add(category.id);
      refreshAll();
    });

    const swatch = document.createElement("span");
    swatch.className = "swatch";
    swatch.style.background = category.color;

    const label = document.createElement("label");
    label.append(box, swatch, category.name);

    const hours = document.createElement("span");
    hours.textContent = `${category.hours} h`;

    const remove = document.createElement("button");
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Delete ${category.name}`);
    remove.addEventListener("click", async () => {
      if (!confirm(`Delete the category ${category.name}?`)) return;
      try {
        await api(`/api/categories/${category.id}`, "DELETE");
        await loadCategories();
        refreshAll();
      } catch (error) {
        alert(error.message);
      }
    });

    const item = document.createElement("li");
    item.append(label, hours, remove);
    return item;
  }));
}

function drawChart(stats) {
  const shown = stats.filter((c) => c.hours > 0 && !hidden.has(c.id));
  const total = shown.reduce((sum, c) => sum + c.hours, 0);
  $("#summary").textContent = total
    ? `${Math.round(total * 100) / 100} hours logged, ${calendar.view.title}`
    : `Nothing logged yet, ${calendar.view.title}`;

  const type = $("#chart-type").value;
  const isBar = type === "bar";
  chart?.destroy();
  chart = new Chart($("#chart"), {
    type,
    data: {
      labels: shown.map((c) => c.name),
      datasets: [{
        data: shown.map((c) => c.hours),
        backgroundColor: shown.map((c) => c.color),
        borderColor: "#ffffff",
        borderWidth: isBar ? 0 : 2,
        borderRadius: isBar ? 4 : 0,
        maxBarThickness: 28,
      }],
    },
    options: {
      indexAxis: isBar ? "y" : "x", // sideways bars leave room for long names
      maintainAspectRatio: false,
      scales: isBar
        ? {
            x: { beginAtZero: true, title: { display: true, text: "Hours" } },
            y: { grid: { display: false } },
          }
        : {},
      plugins: {
        legend: { display: !isBar, position: "bottom" },
        tooltip: {
          callbacks: {
            label: ({ raw }) => ` ${raw} h (${Math.round((raw / total) * 100)}%)`,
          },
        },
      },
    },
  });
}

let latestRequest = 0;

async function refreshStats() {
  const request = ++latestRequest;
  const { currentStart, currentEnd } = calendar.view;
  const stats = await api(`/api/stats?${rangeQuery(currentStart, currentEnd)}`);
  if (request !== latestRequest) return; // a newer request replaced this one
  drawCategories(stats);
  drawChart(stats);
}

function refreshAll() {
  calendar.refetchEvents();
  return refreshStats();
}

async function loadCategories() {
  categories = await api("/api/categories");
}

$("#chart-type").addEventListener("change", refreshStats);

$("#category-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const { name, color } = event.target.elements;
  try {
    await api("/api/categories", "POST", { name: name.value, color: color.value });
    name.value = "";
    await loadCategories();
    refreshStats();
  } catch (error) {
    alert(error.message);
  }
});

// ---------- start ----------

loadCategories().then(buildCalendar);
