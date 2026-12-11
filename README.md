# testjs

## Convert RPG Maker MV maps and common events to searchable HTML

Run the converter with Python 3:

```sh
python mv_map_to_html.py Map022_.json -o Map022-events.html
python mv_map_to_html.py CommonEvents-.json -o CommonEvents.html
```

The converter detects a map or common-event database from the JSON structure.
For maps, the map ID is inferred from filenames such as `Map022_.json`. Use
`--map-id` if the input filename does not include it:

```sh
python mv_map_to_html.py my-map.json --map-id 22 -o my-map-events.html
```

For map names in the page heading and Transfer Player explanations, put the
game's `MapInfos.json` beside the input file or provide it explicitly:

```sh
python mv_map_to_html.py Map022_.json --map-infos path/to/MapInfos.json
```

The HTML explains Control Switches ranges and ON/OFF operations, plus Transfer
Player destination, direction, fade, and map name when MapInfos is available.
It also summarizes event-page requirements such as required switches and
variable thresholds.

The generated page lists event pages and readable commands, and its search box
filters event names, dialogue, image names, conditions, and parameters. Each
map event has a **Copy teleport + activate command** button; each common event
has a **Copy activate command** button for the RPG Maker DevTools console.
Map-event commands transfer to the event's map and start it. Common events
with a manual trigger are queued; autorun/parallel common events are enabled
by turning on their configured switch. Run commands while a game save is
loaded; they cannot run from the title screen. These commands change game
state, so use a copy of the save if you want to preserve it.