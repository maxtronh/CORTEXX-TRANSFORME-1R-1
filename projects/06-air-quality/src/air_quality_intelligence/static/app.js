(() => {
  "use strict";
  const el = (id) => document.getElementById(id);
  const status = el("query-message");
  const state = { map: null, markers: [], locations: [] };

  function notify(text, error) {
    status.textContent = text;
    status.classList.toggle("error", Boolean(error));
  }
  async function getJSON(url) {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Request failed with HTTP " + response.status);
    return body;
  }
  function coordinates() {
    const latText = el("latitude").value, lonText = el("longitude").value;
    const lat = Number(latText), lon = Number(lonText);
    if (!latText || !lonText || !Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
      throw new Error("Enter valid latitude (-90 to 90) and longitude (-180 to 180).");
    }
    return { lat, lon };
  }
  function setBusy(button, active, label) {
    if (active) {
      button.dataset.label = button.textContent;
      button.textContent = label;
    } else if (button.dataset.label) {
      button.textContent = button.dataset.label;
      delete button.dataset.label;
    }
    button.disabled = active;
  }
  function initMap() {
    if (!window.L) return;
    state.map = L.map("map", { scrollWheelZoom: false }).setView([20, 0], 2);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(state.map);
  }
  function resetMarkers() {
    state.markers.forEach((marker) => marker.remove());
    state.markers = [];
  }
  function marker(lat, lon, label, color) {
    if (!state.map || !Number.isFinite(lat) || !Number.isFinite(lon)) return;
    state.markers.push(L.circleMarker([lat, lon], {
      radius: 6, color: color, weight: 2, fillColor: color, fillOpacity: 0.85
    }).addTo(state.map).bindTooltip(label));
  }
  async function loadGround() {
    const button = el("load-ground");
    setBusy(button, true, "Querying OpenAQ…");
    try {
      const point = coordinates();
      notify("Requesting current station metadata from OpenAQ API v3…");
      const radius = Number(el("radius").value);
      const data = await getJSON("/api/ground/locations?lat=" + point.lat + "&lon=" + point.lon + "&radius=" + radius);
      state.locations = data.locations || [];
      resetMarkers();
      marker(point.lat, point.lon, "Study coordinate", "#d9b36c");
      state.locations.forEach((item) => marker(Number(item.latitude), Number(item.longitude), item.name || ("Monitor " + item.id), "#62c4b3"));
      if (state.map) {
        const points = [[point.lat, point.lon]].concat(state.locations.filter(x => x.latitude != null && x.longitude != null).map(x => [Number(x.latitude), Number(x.longitude)]));
        if (points.length > 1) state.map.fitBounds(points, { padding: [24, 24], maxZoom: 12 });
        else state.map.setView([point.lat, point.lon], 10);
      }
      el("map-count").textContent = state.locations.length + " LOCATIONS";
      el("station-count").textContent = String(state.locations.length);
      renderLocations(data.notice);
      notify("OpenAQ returned " + state.locations.length + " station locations. Select a station to request latest readings.");
      el("updated-at").textContent = "GROUND QUERY " + new Date().toISOString();
    } catch (error) {
      notify(error.message, true);
      el("station-state").textContent = error.message;
    } finally { setBusy(button, false); }
  }
  function renderLocations(notice) {
    const target = el("station-state");
    target.replaceChildren();
    if (!state.locations.length) {
      target.textContent = notice || "No stations were returned. This is not evidence of clean air or absence of all monitors.";
      return;
    }
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Select a ground monitoring station");
    const empty = document.createElement("option");
    empty.value = ""; empty.textContent = "Select a station to load readings";
    select.append(empty);
    state.locations.forEach((location) => {
      const option = document.createElement("option");
      option.value = location.id;
      option.textContent = (location.name || "Unnamed station") + " · " + location.id;
      select.append(option);
    });
    select.addEventListener("change", () => { if (select.value) loadLatest(Number(select.value)); });
    target.append(select);
  }
  function formatTime(value) {
    if (!value) return "Not supplied";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? value : parsed.toISOString().replace("T", " ").replace(".000Z", " UTC");
  }
  async function loadLatest(id) {
    try {
      notify("Retrieving latest sensor observations for location " + id + "…");
      const data = await getJSON("/api/ground/locations/" + id + "/latest");
      const body = el("readings-body");
      body.replaceChildren();
      el("reading-count").textContent = data.count + " READINGS";
      if (!data.readings.length) {
        const row = body.insertRow(), cell = row.insertCell();
        cell.colSpan = 5; cell.className = "table-empty";
        cell.textContent = "The source returned no latest readings for this location.";
      }
      data.readings.forEach((reading) => {
        const row = body.insertRow();
        [reading.display_name || reading.parameter || "Unknown",
          reading.value == null ? "—" : String(reading.value),
          reading.unit || "—", formatTime(reading.datetime_utc), "OpenAQ v3"].forEach((value) => {
          row.insertCell().textContent = value;
        });
      });
      notify("Loaded " + data.count + " latest sensor records. Each sensor timestamp is preserved; readings may not be synchronous.");
    } catch (error) { notify(error.message, true); }
  }
  async function loadSatellite() {
    const button = el("load-satellite");
    setBusy(button, true, "Searching NASA CMR…");
    try {
      const point = coordinates(), radius = 0.5;
      const params = new URLSearchParams({
        product: el("product").value,
        west: String(Math.max(-180, point.lon - radius)),
        south: String(Math.max(-90, point.lat - radius)),
        east: String(Math.min(180, point.lon + radius)),
        north: String(Math.min(90, point.lat + radius)),
        limit: "50"
      });
      if (el("start-date").value) params.set("start", el("start-date").value);
      if (el("end-date").value) params.set("end", el("end-date").value);
      notify("Searching NASA Common Metadata Repository…");
      const data = await getJSON("/api/satellite/granules?" + params.toString());
      el("granule-count").textContent = String(data.granule_count);
      el("granule-label").textContent = data.granule_count + " GRANULES";
      el("granule-state").textContent = data.product.warning;
      renderGranules(data.granules);
      notify("NASA CMR returned " + data.granule_count + " granule records. This is catalogue metadata, not a downloaded science product.");
      el("updated-at").textContent = "NASA CMR QUERY " + new Date().toISOString();
    } catch (error) {
      notify(error.message, true);
      el("granule-state").textContent = error.message;
    } finally { setBusy(button, false); }
  }
  function renderGranules(items) {
    const target = el("granules-list");
    target.replaceChildren();
    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "table-empty"; empty.textContent = "No granules matched. Try a wider area or date range.";
      target.append(empty); return;
    }
    items.forEach((item) => {
      const article = document.createElement("article"); article.className = "granule";
      const info = document.createElement("div"), title = document.createElement("strong"), details = document.createElement("small");
      title.textContent = item.title || item.producer_granule_id || item.id || "Untitled granule";
      details.textContent = (item.time_start || "Start unknown") + " · " + (item.time_end || "End unknown");
      info.append(title, details);
      const links = document.createElement("div");
      (item.links || []).slice(0, 2).forEach((url) => {
        const link = document.createElement("a");
        link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
        link.textContent = "Open record"; links.append(link);
      });
      article.append(info, links); target.append(article);
    });
  }
  el("load-ground").addEventListener("click", loadGround);
  el("load-satellite").addEventListener("click", loadSatellite);
  initMap();
  getJSON("/api/health").then((health) => {
    el("service-status").textContent = "SERVICE ONLINE";
    document.querySelector(".live-dot").classList.add("ok");
    if (!health.openaq_key_configured) notify("Service is online. OpenAQ key is not configured; NASA catalogue search is available, but ground-monitor queries need a server-side API key.");
  }).catch(() => {
    el("service-status").textContent = "SERVICE UNAVAILABLE";
    notify("API service is not reachable. Start FastAPI using the project README.", true);
  });
})();
