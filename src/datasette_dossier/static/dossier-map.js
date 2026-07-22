const numberOr = (value, fallback) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
};

const featureStyle = (feature) => {
  const properties = feature.properties || {};
  return {
    color: properties.stroke || "#176b58",
    weight: numberOr(properties["stroke-width"], 3),
    opacity: numberOr(properties["stroke-opacity"], 0.9),
    dashArray: properties["stroke-dasharray"] || null,
    fillColor: properties.fill || properties.stroke || "#176b58",
    fillOpacity: numberOr(properties["fill-opacity"], 0.12),
  };
};

const pointMarker = (leaflet, feature, latlng) => {
  const properties = feature.properties || {};
  const sizes = {small: 5, medium: 7, large: 10};
  const configuredSize = properties["marker-size"];
  const radius = sizes[configuredSize] || numberOr(configuredSize, 7);
  return leaflet.circleMarker(latlng, {
    radius,
    color: properties.stroke || "#ffffff",
    weight: numberOr(properties["stroke-width"], 2),
    fillColor: properties["marker-color"] || properties.fill || "#b42318",
    fillOpacity: numberOr(properties["fill-opacity"], 1),
  });
};

const popupNode = (feature) => {
  const properties = feature.properties || {};
  const label = properties.__dossier_label;
  const popup = properties.__dossier_popup || [];
  if (!label && !popup.length) return null;
  const wrapper = document.createElement("div");
  wrapper.className = "dossier-map-popup";
  if (label) {
    const heading = document.createElement("strong");
    heading.textContent = String(label);
    wrapper.appendChild(heading);
  }
  if (popup.length) {
    const list = document.createElement("dl");
    popup.forEach(({label: itemLabel, value}) => {
      if (value === null || value === undefined || value === "") return;
      const term = document.createElement("dt");
      const description = document.createElement("dd");
      term.textContent = String(itemLabel);
      description.textContent = String(value);
      list.append(term, description);
    });
    wrapper.appendChild(list);
  }
  return wrapper;
};

const makeFeatureAccessible = (feature, featureLayer, popup) => {
  if (!popup) {
    featureLayer.options.interactive = false;
    return;
  }
  const label = feature.properties?.__dossier_label || "Map feature details";
  featureLayer.bindPopup(popup);
  featureLayer.on("add", () => {
    const element = featureLayer.getElement?.();
    if (!element || element.dataset.dossierKeyboardReady) return;
    element.dataset.dossierKeyboardReady = "true";
    element.setAttribute("aria-label", String(label));
    element.setAttribute("role", "button");
    element.setAttribute("tabindex", "0");
    element.addEventListener("keydown", (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      featureLayer.openPopup();
    });
  });
};

const addLegend = (leaflet, map, features) => {
  const entries = new Map();
  features.forEach((feature) => {
    const label = feature.properties && feature.properties.__dossier_legend;
    if (label !== null && label !== undefined && label !== "" && !entries.has(String(label))) {
      entries.set(String(label), feature);
    }
  });
  if (!entries.size) return;
  const control = leaflet.control({position: "bottomright"});
  control.onAdd = () => {
    const legend = leaflet.DomUtil.create("div", "dossier-map-legend");
    const title = document.createElement("strong");
    title.textContent = "Legend";
    legend.appendChild(title);
    entries.forEach((feature, label) => {
      const row = document.createElement("div");
      const swatch = document.createElement("span");
      const style = featureStyle(feature);
      swatch.style.background = style.fillColor;
      swatch.style.borderColor = style.color;
      const text = document.createElement("span");
      text.textContent = label;
      row.append(swatch, text);
      legend.appendChild(row);
    });
    leaflet.DomEvent.disableClickPropagation(legend);
    return legend;
  };
  control.addTo(map);
};

const initializeMap = async (container) => {
  if (container.dataset.dossierMapReady) return;
  container.dataset.dossierMapReady = "loading";
  const status = container.querySelector(".dossier-map-status");
  try {
    const payload = JSON.parse(container.querySelector(".dossier-map-payload").textContent);
    const leaflet = await import(container.dataset.leafletUrl);
    const canvas = container.querySelector(".dossier-map-canvas");
    const map = leaflet.map(canvas, {scrollWheelZoom: false});
    if (payload.config.tile_layer) {
      leaflet.tileLayer(payload.config.tile_layer, {
        maxZoom: payload.config.max_zoom,
        attribution: payload.config.tile_attribution || "",
      }).addTo(map);
    }
    const layer = leaflet.geoJSON(payload.features, {
      style: featureStyle,
      pointToLayer: (feature, latlng) => pointMarker(leaflet, feature, latlng),
      onEachFeature: (feature, featureLayer) => {
        const popup = popupNode(feature);
        makeFeatureAccessible(feature, featureLayer, popup);
      },
    }).addTo(map);
    const bounds = layer.getBounds();
    if (bounds.isValid()) {
      map.fitBounds(bounds, {padding: [20, 20], maxZoom: payload.config.max_zoom});
    } else {
      map.setView([0, 0], 2);
    }
    addLegend(leaflet, map, payload.features.features);
    status.hidden = true;
    container.dataset.dossierMapReady = "true";
  } catch (error) {
    status.textContent = `Map could not be rendered: ${error.message}`;
    status.classList.add("dossier-error");
    container.dataset.dossierMapReady = "error";
  }
};

document.querySelectorAll("[data-dossier-map]").forEach(initializeMap);
