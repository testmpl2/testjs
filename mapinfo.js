
(() => {
    // ==========================================
    // CLEANUP PREVIOUS INSTANCE
    // ==========================================

    const old = document.getElementById("mv-map-inspector");
    if (old) old.remove();

    if (window.MVInspectorTimer) {
        clearInterval(window.MVInspectorTimer);
    }

    if (window.MVInspectorClickHandler) {
        document.removeEventListener(
            "mousedown",
            window.MVInspectorClickHandler,
            true
        );
    }

    if (window.MVEventMarkers) {
        window.MVEventMarkers.forEach(s => {
            if (s.parent) s.parent.removeChild(s);
        });
    }

    window.MVEventMarkers = [];

    let markerMap = {};
    let currentMapId = -1;
    let inspectingEvent = false;
    let inspectedEventId = null;
    let playerReadout = null;

    // ==========================================
    // PANEL
    // ==========================================

    const panel = document.createElement("div");
    panel.id = "mv-map-inspector";

    Object.assign(panel.style, {
        position: "fixed",
        top: "10px",
        right: "10px",
        width: "340px",
        maxHeight: "85vh",
        overflowY: "auto",
        padding: "12px",
        background: "rgba(0,0,0,0.93)",
                  color: "#00ff90",
                  font: "13px monospace",
                  zIndex: "999999",
                  border: "1px solid #00ff90",
                  borderRadius: "6px",
                  pointerEvents: "auto",
                  whiteSpace: "pre-wrap",
                  lineHeight: "1.5"
    });

    const title = document.createElement("div");
    title.textContent = "MAP INSPECTOR";
    title.style.cssText =
    "font-weight:bold;color:#fff;border-bottom:1px solid #00ff90;margin-bottom:8px;padding-bottom:5px";

    const content = document.createElement("div");

    const close = document.createElement("button");
    close.textContent = "×";
    close.style.cssText =
    "position:absolute;right:8px;top:5px;background:#333;color:white;border:0;cursor:pointer;font-size:18px";

    close.onclick = () => {
        clearMarkers();

        document.removeEventListener(
            "mousedown",
            window.MVInspectorClickHandler,
            true
        );

        panel.remove();
        clearInterval(window.MVInspectorTimer);
    };

    panel.append(title, close, content);
    document.body.appendChild(panel);

    // ==========================================
    // UI HELPERS
    // ==========================================

    function makeButton(label, callback) {
        const button = document.createElement("button");

        button.textContent = label;

        Object.assign(button.style, {
            display: "block",
            width: "100%",
            marginTop: "6px",
            padding: "7px",
            background: "#123b2b",
            color: "#00ff90",
            border: "1px solid #00ff90",
            borderRadius: "4px",
            cursor: "pointer",
            font: "12px monospace"
        });

        button.onclick = callback;

        return button;
    }

    function showMessage(message) {
        content.textContent = message;
    }

    // ==========================================
    // PAGE CONDITIONS
    // ==========================================

    function getPageConditions(page) {
        const c = page.conditions;
        const result = [];

        if (c.switch1Valid)
            result.push("Switch " + c.switch1Id + " ON");

        if (c.switch2Valid)
            result.push("Switch " + c.switch2Id + " ON");

        if (c.variableValid)
            result.push(
                "Variable " + c.variableId +
                " >= " + c.variableValue
            );

        if (c.selfSwitchValid)
            result.push(
                "Self Switch " + c.selfSwitchCh + " ON"
            );

        if (c.itemValid)
            result.push("Item ID " + c.itemId);

        if (c.actorValid)
            result.push("Actor ID " + c.actorId);

        return result.length
        ? result.join("\n")
        : "No conditions";
    }

    // ==========================================
    // EVENT INSPECTOR
    // ==========================================

    function inspectEvent(event) {
        const data = event.event();
        const pages = data.pages;

        inspectingEvent = true;
        inspectedEventId = event.eventId();
        content.innerHTML = "";

        const heading = document.createElement("div");

        heading.textContent =
        "EVENT #" + event.eventId() +
        "\n" + data.name;

        heading.style.cssText =
        "color:white;font-weight:bold;margin-bottom:10px";

        content.appendChild(heading);

        content.appendChild(
            makeButton("< BACK TO MAP", update)
        );

        const info = document.createElement("div");

        info.textContent =
        "\nPages available: " + pages.length + "\n";

        content.appendChild(info);

        pages.forEach((page, index) => {
            const section = document.createElement("div");

            Object.assign(section.style, {
                border: "1px solid #555",
                borderRadius: "4px",
                padding: "8px",
                marginTop: "8px",
                background: "#151515"
            });

            const heading = document.createElement("div");

            heading.textContent = "PAGE " + (index + 1);

            heading.style.cssText =
            "color:#fff;font-weight:bold";

            const conditions = document.createElement("div");

            conditions.textContent =
            "Conditions:\n" + getPageConditions(page);

            conditions.style.cssText =
            "color:#00ff90;margin:6px 0;white-space:pre-wrap";

            section.append(heading, conditions);

            section.appendChild(
                makeButton(
                    "PERMANENTLY UNLOCK PAGE " + (index + 1),
                    () => unlockEventPage(event, index)
                )
            );

            section.appendChild(
                makeButton(
                    "TEMPORARILY UNLOCK PAGE " + (index + 1),
                    () => temporarilyUnlockEventPage(event, index)
                )
            );

            content.appendChild(section);
        });

        if (data._mvOriginalConditions || data._mvTemporaryUnlockTimer) {
            content.appendChild(
                makeButton(
                    "RESTORE ORIGINAL CONDITIONS",
                    () => restoreEvent(event)
                )
            );
        }
    }

    // ==========================================
    // UNLOCK PAGE
    // ==========================================

    function unlockEventPage(event, selected) {
        const data = event.event();
        const pages = data.pages;

        if (!pages[selected]) return;

        if (!confirm(
            "Permanently unlock Page " + (selected + 1) +
            " of Event #" + event.eventId() +
            " until the original conditions are restored?"
        )) return;

        if (!data._mvOriginalConditions) {
            const originalConditions =
                data._mvTemporaryUnlockConditions ||
                pages.map(page => page.conditions);

            data._mvOriginalConditions = JSON.parse(
                JSON.stringify(originalConditions)
            );
        }

        if (data._mvTemporaryUnlockTimer) {
            clearTimeout(data._mvTemporaryUnlockTimer);
            delete data._mvTemporaryUnlockTimer;
            delete data._mvTemporaryUnlockConditions;
        }

        disableOtherEventPages(event, selected);

        console.log(
            "[MV Inspector] Permanently unlocked event",
            event.eventId(),
            "page",
            selected + 1
        );

        inspectEvent(event);
    }

    function disableOtherEventPages(event, selected) {
        const pages = event.event().pages;

        pages.forEach(page => {
            const c = page.conditions;

            c.switch1Valid = false;
            c.switch2Valid = false;
            c.variableValid = false;
            c.selfSwitchValid = false;
            c.itemValid = false;
            c.actorValid = false;
        });

        // Prevent higher-numbered pages from overriding
        // the selected page.
        for (let i = selected + 1; i < pages.length; i++) {
            const c = pages[i].conditions;

            c.switch1Valid = true;
            c.switch1Id = 999999;
        }

        event.refresh();
    }

    function temporarilyUnlockEventPage(event, selected) {
        const data = event.event();

        if (!data.pages[selected]) return;

        const input = prompt(
            "Temporarily unlock Page " + (selected + 1) +
            " for how many seconds?",
            "10"
        );

        if (input === null) return;

        const seconds = Number(input);

        if (
            !Number.isSafeInteger(seconds) ||
            seconds <= 0 ||
            seconds > 2147483
        ) {
            alert("Enter a whole number of seconds between 1 and 2147483.");
            return;
        }

        if (data._mvTemporaryUnlockTimer) {
            clearTimeout(data._mvTemporaryUnlockTimer);
        } else {
            data._mvTemporaryUnlockConditions = data.pages.map(page =>
                JSON.parse(JSON.stringify(page.conditions))
            );
        }

        disableOtherEventPages(event, selected);

        data._mvTemporaryUnlockTimer = setTimeout(() => {
            data.pages.forEach((page, index) => {
                page.conditions = JSON.parse(
                    JSON.stringify(data._mvTemporaryUnlockConditions[index])
                );
            });

            delete data._mvTemporaryUnlockTimer;
            delete data._mvTemporaryUnlockConditions;
            event.refresh();

            console.log(
                "[MV Inspector] Temporary unlock expired for event",
                event.eventId()
            );

            if (inspectingEvent && inspectedEventId === event.eventId()) {
                inspectEvent(event);
            }
        }, seconds * 1000);

        console.log(
            "[MV Inspector] Temporarily unlocked event",
            event.eventId(),
            "page",
            selected + 1,
            "for",
            seconds,
            "seconds"
        );

        inspectEvent(event);
    }

    // ==========================================
    // RESTORE ORIGINAL CONDITIONS
    // ==========================================

    function restoreEvent(event) {
        const data = event.event();

        if (!data._mvOriginalConditions && !data._mvTemporaryUnlockConditions) return;

        if (!confirm("Restore original event conditions?")) {
            return;
        }

        const conditionsToRestore =
            data._mvOriginalConditions || data._mvTemporaryUnlockConditions;

        if (data._mvTemporaryUnlockTimer) {
            clearTimeout(data._mvTemporaryUnlockTimer);
            delete data._mvTemporaryUnlockTimer;
            delete data._mvTemporaryUnlockConditions;
        }

        data.pages.forEach((page, index) => {
            page.conditions = JSON.parse(JSON.stringify(conditionsToRestore[index]));
        });

        delete data._mvOriginalConditions;

        event.refresh();

        console.log(
            "[MV Inspector] Restored event",
            event.eventId()
        );

        inspectEvent(event);
    }

    // ==========================================
    // CLEAR MARKERS
    // ==========================================

    function clearMarkers() {
        window.MVEventMarkers.forEach(sprite => {
            if (sprite.parent && sprite.transform) {
                sprite.parent.removeChild(sprite);
            }

            if (sprite.transform && sprite.destroy) {
                sprite.destroy();
            }
        });

        window.MVEventMarkers = [];
        markerMap = {};
    }

    // ==========================================
    // CREATE MARKER
    // ==========================================

    function createMarker(event) {
        const scene = SceneManager._scene;

        if (!scene || !scene._spriteset ||
            !scene._spriteset._tilemap) return;

        const tw = $gameMap.tileWidth();
        const th = $gameMap.tileHeight();

        const bitmap = new Bitmap(tw, th);

        bitmap.fillRect(
            0, 0, tw, th,
            "rgba(255,220,0,0.45)"
        );

        bitmap.fontSize = 16;
        bitmap.textColor = "#ffffff";
        bitmap.outlineColor = "#000000";
        bitmap.outlineWidth = 4;

        bitmap.drawText(
            "#" + event.eventId(),
                        0, 0, tw, th,
                        "center"
        );

        const sprite = new Sprite(bitmap);

        sprite.z = 9;

        scene._spriteset._tilemap.addChild(sprite);

        window.MVEventMarkers.push(sprite);

        markerMap[event.eventId()] = sprite;

        return sprite;
    }

    // ==========================================
    // UPDATE MARKERS
    // ==========================================

    function updateMarkers() {
        if (!$gameMap || !$dataMap) return;

        const scene = SceneManager._scene;

        if (!scene || !scene._spriteset ||
            !scene._spriteset._tilemap) return;

        const tilemap = scene._spriteset._tilemap;
        const events = $gameMap.events();

        events.forEach(event => {
            const existing = markerMap[event.eventId()];

            if (
                existing &&
                (!existing.transform || existing.parent !== tilemap)
            ) {
                if (existing.parent && existing.transform) {
                    existing.parent.removeChild(existing);
                }

                if (existing.transform && existing.destroy) {
                    existing.destroy();
                }

                window.MVEventMarkers = window.MVEventMarkers.filter(
                    sprite => sprite !== existing
                );
                delete markerMap[event.eventId()];
            }

            if (!markerMap[event.eventId()]) {
                createMarker(event);
            }
        });

        events.forEach(event => {
            const sprite = markerMap[event.eventId()];

            if (!sprite) return;

            sprite.x =
            event.screenX() -
            $gameMap.tileWidth() / 2;

            sprite.y =
            event.screenY() -
            $gameMap.tileHeight();

            sprite.visible = !event.isTransparent();
        });
    }

    // ==========================================
    // CTRL + LEFT CLICK DETECTION
    // ==========================================

    function installEventClickHandler() {
        window.MVInspectorClickHandler = function(e) {
            if (!e.ctrlKey || e.button !== 0) return;

            if (!window.$gameMap || !$gamePlayer) return;

            // Do not intercept clicks inside the inspector.
            if (panel.contains(e.target)) return;

            const scene = SceneManager._scene;

            if (!scene || !scene._spriteset) return;

            const canvas = Graphics._canvas;

            if (!canvas) return;

            const rect = canvas.getBoundingClientRect();

            const scaleX = Graphics.width / rect.width;
            const scaleY = Graphics.height / rect.height;

            const mouseX =
            (e.clientX - rect.left) * scaleX;

            const mouseY =
            (e.clientY - rect.top) * scaleY;

            const tw = $gameMap.tileWidth();
            const th = $gameMap.tileHeight();

            const events = $gameMap.events();

            for (const event of events) {
                if (event.isTransparent()) continue;

                const markerX = event.screenX() - tw / 2;
                const markerY = event.screenY() - th;

                if (
                    mouseX >= markerX &&
                    mouseX <= markerX + tw &&
                    mouseY >= markerY &&
                    mouseY <= markerY + th
                ) {
                    e.preventDefault();
                    e.stopPropagation();
                    e.stopImmediatePropagation();

                    inspectEvent(event);

                    console.log(
                        "[MV Inspector] Selected event:",
                        event.eventId()
                    );

                    return;
                }
            }
        };

        document.addEventListener(
            "mousedown",
            window.MVInspectorClickHandler,
            true
        );
    }

    function updatePlayerReadout() {
        if (!playerReadout || !window.$gamePlayer) return;

        const player = $gamePlayer;

        playerReadout.textContent = [
            `X:            ${player.x}`,
            `Y:            ${player.y}`,
            `Real X:       ${player._realX}`,
            `Real Y:       ${player._realY}`,
            `Direction:    ${player.direction()}`
        ].join("\n");
    }

    // ==========================================
    // MAP INFORMATION
    // ==========================================

    function update() {
        if (!window.$gameMap || !$dataMap) {
            showMessage("Game data not initialized.");
            return;
        }

        inspectingEvent = false;
        inspectedEventId = null;
        const map = $gameMap;
        const data = $dataMap;

        const events = map.events();

        if (currentMapId !== map.mapId()) {
            clearMarkers();
            currentMapId = map.mapId();
        }

        updateMarkers();

        const linesBeforePlayer = [
            "MAP INFORMATION",
            "------------------------",
            `Map ID:       ${map.mapId()}`,
            `Map Name:     ${$dataMapInfos[map.mapId()]?.name || data.displayName || "(unnamed)"}`,
            `Width:        ${map.width()}`,
            `Height:       ${map.height()}`,
            `Scroll Type:  ${data.scrollType}`,
            "",
            "PLAYER",
            "------------------------"
        ];

        const linesAfterPlayer = [
            "",
            "MAP STATE",
            "------------------------",
            `Events:       ${events.length}`,
            `Vehicles:     ${map.vehicles().length}`,
            `Tileset ID:   ${map.tilesetId()}`,
            `Encounter:    ${map.encounterList().length}`,
            `Passage:      ${map.isPassable($gamePlayer.x, $gamePlayer.y, 2)}`,
            "",
            "EVENT LIST",
            "------------------------",
            ...events.map(e =>
                `#${e.eventId()} ${e.event().name} (${e.x}, ${e.y})`
            ),
            "",
            "CTRL + LEFT CLICK",
            "ON AN EVENT MARKER TO INSPECT"
        ];

        content.textContent = linesBeforePlayer.join("\n");

        playerReadout = document.createElement("div");
        content.appendChild(playerReadout);
        content.appendChild(
            document.createTextNode("\n" + linesAfterPlayer.join("\n"))
        );
        updatePlayerReadout();
    }

    // ==========================================
    // START
    // ==========================================

    installEventClickHandler();

    update();

    window.MVInspectorTimer = setInterval(() => {
        if (!document.getElementById("mv-map-inspector")) {
            clearMarkers();

            document.removeEventListener(
                "mousedown",
                window.MVInspectorClickHandler,
                true
            );

            clearInterval(window.MVInspectorTimer);
            return;
        }

        if (
            !inspectingEvent &&
            window.$gameMap &&
            $dataMap &&
            currentMapId !== $gameMap.mapId()
        ) {
            update();
        } else {
            updateMarkers();

            if (!inspectingEvent) {
                updatePlayerReadout();
            }
        }
    }, 250);

    console.log(
        "RPG Maker MV Map Inspector loaded successfully."
    );

    console.log(
        "Hold CTRL and left-click an event marker to inspect it."
    );

})();
