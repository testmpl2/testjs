# testjs

## Convert RPG Maker MV maps to searchable HTML

Run the converter with Python 3:

```sh
python mv_map_to_html.py Map022_.json -o Map022-events.html
```

The map ID is inferred from filenames such as `Map022_.json`. Use `--map-id`
if the input filename does not include it:

```sh
python mv_map_to_html.py my-map.json --map-id 22 -o my-map-events.html
```

The generated page lists event pages and readable commands, and its search box
filters event names, dialogue, image names, conditions, and parameters. Each
event has a **Copy teleport + activate command** button for the RPG Maker
DevTools console. Run the copied command while a game save is loaded; it
transfers to the event's map and starts the event. When an event has a
`switch1` page condition, the command turns that switch on. This changes game
state, so use a copy of the save if you want to preserve it.