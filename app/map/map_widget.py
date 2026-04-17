"""
Map widget using Leaflet.js via QWebEngineView.
Provides interactive satellite map with waypoint placement,
geocoding search, fit-to-route, and multiple tile providers.
"""

import json
from PyQt5.QtCore import pyqtSignal, QUrl
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEnginePage
from PyQt5.QtWebChannel import QWebChannel
from PyQt5.QtCore import QObject, pyqtSlot


class MapBridge(QObject):
    """Bridge between JavaScript (Leaflet) and Python (PyQt5)."""

    waypoint_added = pyqtSignal(float, float)
    waypoint_moved = pyqtSignal(int, float, float)
    waypoint_removed = pyqtSignal(int)

    @pyqtSlot(float, float)
    def onMapClick(self, lat, lng):
        self.waypoint_added.emit(lat, lng)

    @pyqtSlot(int, float, float)
    def onMarkerMoved(self, index, lat, lng):
        self.waypoint_moved.emit(index, lat, lng)

    @pyqtSlot(int)
    def onMarkerRemoved(self, index):
        self.waypoint_removed.emit(index)


class MapWidget(QWebEngineView):
    """Interactive map widget with satellite imagery and waypoint support."""

    waypoint_added = pyqtSignal(float, float)
    waypoint_moved = pyqtSignal(int, float, float)
    waypoint_removed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bridge = MapBridge()
        self.bridge.waypoint_added.connect(self.waypoint_added)
        self.bridge.waypoint_moved.connect(self.waypoint_moved)
        self.bridge.waypoint_removed.connect(self.waypoint_removed)

        self.channel = QWebChannel()
        self.channel.registerObject("bridge", self.bridge)
        self.page().setWebChannel(self.channel)

        self._load_map()

    def _load_map(self):
        html = self._generate_map_html()
        self.setHtml(html)

    def _generate_map_html(self):
        return '''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8"/>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="qrc:///qtwebchannel/qwebchannel.js"></script>
    <style>
        * { margin: 0; padding: 0; }
        html, body { width: 100%; height: 100%; overflow: hidden; }
        #map { width: 100%; height: 100%; }

        .waypoint-label {
            background: rgba(0,0,0,0.8);
            border: none;
            border-radius: 4px;
            color: white;
            font-size: 11px;
            font-weight: bold;
            padding: 2px 6px;
            white-space: nowrap;
        }

        .segment-label {
            background: rgba(20, 20, 40, 0.85);
            border: 1px solid rgba(41, 121, 255, 0.6);
            border-radius: 4px;
            color: #8cf;
            font-size: 10px;
            font-weight: bold;
            padding: 2px 5px;
            white-space: nowrap;
            pointer-events: none;
        }

        .context-menu {
            position: absolute;
            background: #2b2b2b;
            border: 1px solid #555;
            border-radius: 6px;
            padding: 4px 0;
            z-index: 10000;
            min-width: 160px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.4);
            font-family: 'Segoe UI', sans-serif;
            font-size: 13px;
        }
        .context-menu-item {
            padding: 8px 16px;
            color: #eee;
            cursor: pointer;
        }
        .context-menu-item:hover {
            background: #3a6dd4;
        }

        .leaflet-control-zoom a {
            background: #2b2b2b !important;
            color: #eee !important;
            border-color: #555 !important;
        }
        .leaflet-control-zoom a:hover {
            background: #3a3a3a !important;
        }

        /* Search box */
        .search-container {
            position: absolute;
            top: 10px;
            left: 55px;
            z-index: 1000;
            display: flex;
            flex-direction: column;
            font-family: 'Segoe UI', sans-serif;
        }
        .search-row {
            display: flex;
            gap: 4px;
        }
        .search-input {
            width: 280px;
            padding: 8px 12px;
            border: 1px solid #555;
            border-radius: 6px;
            background: rgba(30,30,46,0.95);
            color: #eee;
            font-size: 13px;
            outline: none;
        }
        .search-input:focus {
            border-color: #2979ff;
        }
        .search-input::placeholder {
            color: #666;
        }
        .search-btn {
            padding: 8px 14px;
            border: 1px solid #555;
            border-radius: 6px;
            background: rgba(41,121,255,0.9);
            color: #fff;
            font-size: 13px;
            font-weight: bold;
            cursor: pointer;
        }
        .search-btn:hover {
            background: rgba(58,138,255,1);
        }
        .fit-btn {
            padding: 8px 10px;
            border: 1px solid #555;
            border-radius: 6px;
            background: rgba(30,30,46,0.95);
            color: #eee;
            font-size: 15px;
            cursor: pointer;
            title: "Показать весь маршрут";
        }
        .fit-btn:hover {
            background: rgba(50,50,70,1);
            border-color: #2979ff;
        }

        /* Search results dropdown */
        .search-results {
            background: rgba(30,30,46,0.97);
            border: 1px solid #555;
            border-radius: 6px;
            margin-top: 4px;
            max-height: 240px;
            overflow-y: auto;
            display: none;
        }
        .search-result-item {
            padding: 8px 12px;
            color: #ccc;
            cursor: pointer;
            font-size: 12px;
            border-bottom: 1px solid #333;
        }
        .search-result-item:hover {
            background: #3a6dd4;
            color: #fff;
        }
        .search-result-item:last-child {
            border-bottom: none;
        }
        .search-result-name {
            font-weight: bold;
            color: #eee;
            font-size: 13px;
        }
    </style>
</head>
<body>
<div id="map"></div>

<!-- Search UI -->
<div class="search-container" id="searchContainer">
    <div class="search-row">
        <input type="text" class="search-input" id="searchInput"
               placeholder="Поиск места или координаты..."
               autocomplete="off"/>
        <button class="search-btn" onclick="doSearch()">Найти</button>
        <button class="fit-btn" onclick="fitToMarkers()" title="Показать весь маршрут">&#x2316;</button>
    </div>
    <div class="search-results" id="searchResults"></div>
</div>

<script>
    var bridge = null;
    var map = null;
    var markers = [];
    var polyline = null;
    var segmentLabels = [];
    var clickEnabled = true;
    var contextMenu = null;
    var searchMarker = null;

    var waypointColors = {
        'entry': '#00e676',
        'waypoint': '#2979ff',
        'pause': '#ffab00',
        'action': '#e040fb',
        'end': '#ff1744'
    };

    function createIcon(color, label, wpType) {
        if (wpType === 'entry') {
            return L.divIcon({
                className: 'custom-marker',
                html: '<svg width="36" height="46" viewBox="0 0 36 46">' +
                      '<path d="M18 0 C8 0 0 8 0 18 C0 31 18 46 18 46 S36 31 36 18 C36 8 28 0 18 0Z" ' +
                      'fill="' + color + '" stroke="#fff" stroke-width="2"/>' +
                      '<circle cx="18" cy="16" r="8" fill="white"/>' +
                      '<text x="18" y="13" text-anchor="middle" font-size="8" font-weight="bold" fill="' + color + '">GPS</text>' +
                      '<text x="18" y="22" text-anchor="middle" font-size="7" font-weight="bold" fill="' + color + '">0,0</text>' +
                      '</svg>',
                iconSize: [36, 46],
                iconAnchor: [18, 46],
                popupAnchor: [0, -46]
            });
        }
        return L.divIcon({
            className: 'custom-marker',
            html: '<svg width="28" height="40" viewBox="0 0 28 40">' +
                  '<path d="M14 0 C6.3 0 0 6.3 0 14 C0 24.5 14 40 14 40 S28 24.5 28 14 C28 6.3 21.7 0 14 0Z" ' +
                  'fill="' + color + '" stroke="#fff" stroke-width="2"/>' +
                  '<circle cx="14" cy="14" r="6" fill="white"/>' +
                  '<text x="14" y="17" text-anchor="middle" font-size="10" font-weight="bold" fill="' + color + '">' +
                  label + '</text></svg>',
            iconSize: [28, 40],
            iconAnchor: [14, 40],
            popupAnchor: [0, -40]
        });
    }

    function calcBearing(lat1, lng1, lat2, lng2) {
        var dLng = (lng2 - lng1) * Math.PI / 180;
        var lat1r = lat1 * Math.PI / 180;
        var lat2r = lat2 * Math.PI / 180;
        var y = Math.sin(dLng) * Math.cos(lat2r);
        var x = Math.cos(lat1r) * Math.sin(lat2r) - Math.sin(lat1r) * Math.cos(lat2r) * Math.cos(dLng);
        var brng = Math.atan2(y, x) * 180 / Math.PI;
        return (brng + 360) % 360;
    }

    // ─── Search / Geocoding ────────────────────────────────

    function doSearch() {
        var query = document.getElementById('searchInput').value.trim();
        if (!query) return;

        // Check if it's coordinates: "43.0, 47.5" or "43.0 47.5"
        var coordMatch = query.match(/^\\s*(-?\\d+\\.?\\d*)\\s*[,;\\s]\\s*(-?\\d+\\.?\\d*)\\s*$/);
        if (coordMatch) {
            var lat = parseFloat(coordMatch[1]);
            var lng = parseFloat(coordMatch[2]);
            if (lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180) {
                goToLocation(lat, lng, '\\u041a\\u043e\\u043e\\u0440\\u0434\\u0438\\u043d\\u0430\\u0442\\u044b: ' + lat.toFixed(4) + ', ' + lng.toFixed(4));
                hideSearchResults();
                return;
            }
        }

        // Nominatim geocoding (OpenStreetMap)
        var url = 'https://nominatim.openstreetmap.org/search?format=json&limit=6&q=' + encodeURIComponent(query);
        fetch(url, { headers: { 'Accept-Language': 'ru,en' } })
            .then(function(r) { return r.json(); })
            .then(function(results) {
                showSearchResults(results);
            })
            .catch(function(err) {
                console.error('Search error:', err);
            });
    }

    function showSearchResults(results) {
        var container = document.getElementById('searchResults');
        container.innerHTML = '';

        if (results.length === 0) {
            container.innerHTML = '<div class="search-result-item" style="color:#888;cursor:default;">\\u041d\\u0438\\u0447\\u0435\\u0433\\u043e \\u043d\\u0435 \\u043d\\u0430\\u0439\\u0434\\u0435\\u043d\\u043e</div>';
            container.style.display = 'block';
            return;
        }

        results.forEach(function(r) {
            var div = document.createElement('div');
            div.className = 'search-result-item';
            var parts = r.display_name.split(',');
            var name = parts[0];
            var rest = parts.slice(1, 3).join(',');
            div.innerHTML = '<div class="search-result-name">' + name + '</div>' +
                            '<div style="font-size:11px;color:#999;">' + rest + '</div>';
            div.onclick = function() {
                goToLocation(parseFloat(r.lat), parseFloat(r.lon), name);
                hideSearchResults();
            };
            container.appendChild(div);
        });
        container.style.display = 'block';
    }

    function hideSearchResults() {
        document.getElementById('searchResults').style.display = 'none';
    }

    function goToLocation(lat, lng, name) {
        // Remove old search marker
        if (searchMarker) { map.removeLayer(searchMarker); }

        map.setView([lat, lng], 15);

        // Temporary search marker (red circle)
        searchMarker = L.circleMarker([lat, lng], {
            radius: 10, color: '#ff5252', fillColor: '#ff5252',
            fillOpacity: 0.4, weight: 2
        }).addTo(map);
        searchMarker.bindTooltip(name, {
            className: 'waypoint-label',
            direction: 'top',
            offset: [0, -12],
            permanent: true
        }).openTooltip();

        // Auto-remove after 8 seconds
        setTimeout(function() {
            if (searchMarker) { map.removeLayer(searchMarker); searchMarker = null; }
        }, 8000);
    }

    function fitToMarkers() {
        if (markers.length === 0) return;
        if (markers.length === 1) {
            map.setView(markers[0].getLatLng(), 15);
            return;
        }
        var group = L.featureGroup(markers);
        map.fitBounds(group.getBounds().pad(0.15));
    }

    // ─── Map init ──────────────────────────────────────────

    function initMap() {
        map = L.map('map', {
            center: [43.0, 47.5],
            zoom: 7,
            zoomControl: true
        });

        // Google Satellite (best zoom, great coverage)
        var googleSat = L.tileLayer(
            'https://mt1.google.com/vt/lyrs=s&x={x}&y={y}&z={z}',
            { attribution: 'Google', maxZoom: 22 }
        );

        // Google Hybrid (satellite + labels)
        var googleHybrid = L.tileLayer(
            'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
            { attribution: 'Google', maxZoom: 22 }
        );

        // Esri Satellite
        var esriSat = L.tileLayer(
            'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            { attribution: 'Esri', maxZoom: 19 }
        );

        // OpenStreetMap
        var osm = L.tileLayer(
            'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
            { attribution: '&copy; OpenStreetMap', maxZoom: 19 }
        );

        // OpenTopoMap (topographic)
        var topo = L.tileLayer(
            'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
            { attribution: 'OpenTopoMap', maxZoom: 17 }
        );

        googleHybrid.addTo(map);

        L.control.layers({
            'Google \\u0421\\u043f\\u0443\\u0442\\u043d\\u0438\\u043a + \\u043d\\u0430\\u0437\\u0432\\u0430\\u043d\\u0438\\u044f': googleHybrid,
            'Google \\u0421\\u043f\\u0443\\u0442\\u043d\\u0438\\u043a': googleSat,
            'Esri \\u0421\\u043f\\u0443\\u0442\\u043d\\u0438\\u043a': esriSat,
            'OpenStreetMap': osm,
            '\\u0422\\u043e\\u043f\\u043e\\u0433\\u0440\\u0430\\u0444\\u0438\\u0447\\u0435\\u0441\\u043a\\u0430\\u044f': topo
        }).addTo(map);

        // Coordinate display
        var coordDiv = L.control({position: 'bottomleft'});
        coordDiv.onAdd = function() {
            var div = L.DomUtil.create('div');
            div.id = 'coords';
            div.style.cssText = 'background:rgba(0,0,0,0.75);color:#eee;padding:6px 12px;' +
                                'border-radius:4px;font-family:monospace;font-size:12px;';
            div.innerHTML = '\\u0428\\u0438\\u0440: --  \\u0414\\u043e\\u043b: --';
            return div;
        };
        coordDiv.addTo(map);

        map.on('mousemove', function(e) {
            document.getElementById('coords').innerHTML =
                '\\u0428\\u0438\\u0440: ' + e.latlng.lat.toFixed(6) + '  \\u0414\\u043e\\u043b: ' + e.latlng.lng.toFixed(6);
        });

        map.on('click', function(e) {
            hideContextMenu();
            hideSearchResults();
            if (clickEnabled && bridge) {
                bridge.onMapClick(e.latlng.lat, e.latlng.lng);
            }
        });

        map.on('contextmenu', function(e) {
            e.originalEvent.preventDefault();
        });

        L.control.scale({imperial: false}).addTo(map);

        // Search on Enter key
        document.getElementById('searchInput').addEventListener('keydown', function(e) {
            if (e.key === 'Enter') { doSearch(); }
            if (e.key === 'Escape') { hideSearchResults(); }
        });

        // Prevent map clicks when interacting with search
        var searchContainer = document.getElementById('searchContainer');
        searchContainer.addEventListener('click', function(e) { e.stopPropagation(); });
        searchContainer.addEventListener('mousedown', function(e) { e.stopPropagation(); });
    }

    function addMarker(index, lat, lng, wpType, label) {
        var color = waypointColors[wpType] || waypointColors['waypoint'];
        var iconLabel = wpType === 'entry' ? 'E' : (index + 1).toString();
        var marker = L.marker([lat, lng], {
            icon: createIcon(color, iconLabel, wpType),
            draggable: true,
            zIndexOffset: wpType === 'entry' ? 1000 : 0
        });

        marker.wpIndex = index;
        marker.wpType = wpType;

        var tooltipText = label + '<br>(' + lat.toFixed(6) + ', ' + lng.toFixed(6) + ')';
        if (wpType === 'entry') {
            tooltipText = '<b>\\u0422\\u041e\\u0427\\u041a\\u0410 \\u0412\\u0425\\u041e\\u0414\\u0410 (\\u041d\\u0430\\u0447\\u0430\\u043b\\u043e \\u043a\\u043e\\u043e\\u0440\\u0434\\u0438\\u043d\\u0430\\u0442)</b><br>GPS: ' + lat.toFixed(6) + ', ' + lng.toFixed(6) +
                          '<br>\\u041b\\u043e\\u043a\\u0430\\u043b\\u044c\\u043d\\u043e: X=0, Y=0';
        }
        marker.bindTooltip(tooltipText, {
            className: 'waypoint-label',
            direction: 'top',
            offset: wpType === 'entry' ? [0, -48] : [0, -42]
        });

        marker.on('dragend', function(e) {
            var pos = e.target.getLatLng();
            if (bridge) {
                bridge.onMarkerMoved(marker.wpIndex, pos.lat, pos.lng);
            }
        });

        marker.on('contextmenu', function(e) {
            e.originalEvent.preventDefault();
            e.originalEvent.stopPropagation();
            showMarkerContextMenu(e.originalEvent, marker.wpIndex);
        });

        marker.addTo(map);
        markers.push(marker);
        updatePolyline();
    }

    function updatePolyline() {
        if (polyline) { map.removeLayer(polyline); }
        segmentLabels.forEach(function(sl) { map.removeLayer(sl); });
        segmentLabels = [];

        if (markers.length > 1) {
            var coords = markers.map(function(m) { return m.getLatLng(); });

            polyline = L.polyline(coords, {
                color: '#2979ff',
                weight: 3,
                opacity: 0.8,
                dashArray: '10, 8'
            }).addTo(map);

            for (var i = 0; i < markers.length - 1; i++) {
                (function(idx) {
                    var p1 = markers[idx].getLatLng();
                    var p2 = markers[idx+1].getLatLng();
                    var dist = p1.distanceTo(p2);
                    var bearing = calcBearing(p1.lat, p1.lng, p2.lat, p2.lng);
                    var distStr = dist >= 1000 ?
                        (dist / 1000).toFixed(2) + ' \\u043a\\u043c' :
                        dist.toFixed(0) + ' \\u043c';
                    var tooltipText = '\\u0423\\u0447. ' + (idx+1) + ': ' + bearing.toFixed(0) + '\\u00b0 | ' + distStr;

                    var hoverLine = L.polyline([p1, p2], {
                        color: 'transparent',
                        weight: 20,
                        opacity: 0
                    }).addTo(map);

                    hoverLine.bindTooltip(tooltipText, {
                        className: 'segment-label',
                        sticky: true,
                        direction: 'top',
                        offset: [0, -10]
                    });

                    segmentLabels.push(hoverLine);
                })(i);
            }
        }
    }

    function clearMarkers() {
        markers.forEach(function(m) { map.removeLayer(m); });
        markers = [];
        if (polyline) { map.removeLayer(polyline); polyline = null; }
        segmentLabels.forEach(function(lbl) { map.removeLayer(lbl); });
        segmentLabels = [];
    }

    function removeMarker(index) {
        if (index >= 0 && index < markers.length) {
            map.removeLayer(markers[index]);
            markers.splice(index, 1);
            markers.forEach(function(m, i) { m.wpIndex = i; });
            updatePolyline();
        }
    }

    function refreshAllMarkers(waypointsJson) {
        clearMarkers();
        var waypoints = JSON.parse(waypointsJson);
        waypoints.forEach(function(wp, i) {
            addMarker(i, wp.lat, wp.lng, wp.type, wp.label);
        });
    }

    function setMapCenter(lat, lng, zoom) {
        map.setView([lat, lng], zoom);
    }

    function setClickEnabled(enabled) {
        clickEnabled = enabled;
    }

    function showMarkerContextMenu(event, index) {
        hideContextMenu();
        contextMenu = document.createElement('div');
        contextMenu.className = 'context-menu';
        contextMenu.innerHTML =
            '<div class="context-menu-item" onclick="deleteWaypoint(' + index + ')">\\u0423\\u0434\\u0430\\u043b\\u0438\\u0442\\u044c \\u0442\\u043e\\u0447\\u043a\\u0443</div>';
        contextMenu.style.left = event.clientX + 'px';
        contextMenu.style.top = event.clientY + 'px';
        document.body.appendChild(contextMenu);
        setTimeout(function() {
            document.addEventListener('click', hideContextMenu, {once: true});
        }, 10);
    }

    function hideContextMenu() {
        if (contextMenu && contextMenu.parentNode) {
            contextMenu.parentNode.removeChild(contextMenu);
            contextMenu = null;
        }
    }

    function deleteWaypoint(index) {
        hideContextMenu();
        if (bridge) { bridge.onMarkerRemoved(index); }
    }

    function calculateTotalDistance() {
        var total = 0;
        for (var i = 1; i < markers.length; i++) {
            total += markers[i-1].getLatLng().distanceTo(markers[i].getLatLng());
        }
        return total;
    }

    var simMarker = null;
    var simRunning = false;

    function startSimulation(speed) {
        if (markers.length < 2 || simRunning) return;
        simRunning = true;

        if (simMarker) { map.removeLayer(simMarker); }
        var startPos = markers[0].getLatLng();
        simMarker = L.circleMarker(startPos, {
            radius: 8, color: '#00e676', fillColor: '#00e676',
            fillOpacity: 1, weight: 2
        }).addTo(map);

        var segIdx = 0;
        var progress = 0;

        function step() {
            if (!simRunning || segIdx >= markers.length - 1) {
                simRunning = false;
                return;
            }
            var from = markers[segIdx].getLatLng();
            var to = markers[segIdx + 1].getLatLng();
            var segDist = from.distanceTo(to);
            var stepSize = speed / segDist;

            progress += stepSize;
            if (progress >= 1) {
                progress = 0;
                segIdx++;
                if (segIdx >= markers.length - 1) {
                    simRunning = false;
                    return;
                }
            }

            var curFrom = markers[segIdx].getLatLng();
            var curTo = markers[segIdx + 1].getLatLng();
            var lat = curFrom.lat + (curTo.lat - curFrom.lat) * progress;
            var lng = curFrom.lng + (curTo.lng - curFrom.lng) * progress;
            simMarker.setLatLng([lat, lng]);

            requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    }

    function stopSimulation() {
        simRunning = false;
        if (simMarker) { map.removeLayer(simMarker); simMarker = null; }
    }

    new QWebChannel(qt.webChannelTransport, function(channel) {
        bridge = channel.objects.bridge;
        initMap();
    });
</script>
</body>
</html>'''

    def add_marker(self, index, lat, lng, wp_type, label):
        js = f"addMarker({index}, {lat}, {lng}, '{wp_type}', '{label}');"
        self.page().runJavaScript(js)

    def remove_marker(self, index):
        self.page().runJavaScript(f"removeMarker({index});")

    def clear_markers(self):
        self.page().runJavaScript("clearMarkers();")

    def refresh_markers(self, waypoints):
        wp_json = json.dumps(waypoints)
        js = f"refreshAllMarkers('{wp_json}');"
        self.page().runJavaScript(js)

    def set_center(self, lat, lng, zoom=15):
        self.page().runJavaScript(f"setMapCenter({lat}, {lng}, {zoom});")

    def set_click_enabled(self, enabled):
        val = "true" if enabled else "false"
        self.page().runJavaScript(f"setClickEnabled({val});")

    def get_total_distance(self, callback):
        self.page().runJavaScript("calculateTotalDistance();", callback)

    def start_simulation(self, speed=5):
        self.page().runJavaScript(f"startSimulation({speed});")

    def stop_simulation(self):
        self.page().runJavaScript("stopSimulation();")

    def fit_to_markers(self):
        self.page().runJavaScript("fitToMarkers();")
