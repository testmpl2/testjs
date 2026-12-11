#!/usr/bin/env python3
"""Convert an RPG Maker MV map JSON file into a searchable HTML event browser."""

import argparse
import html
import json
import re
import sys
from pathlib import Path


COMMAND_NAMES = {
    0: "End of event list",
    101: "Show text",
    102: "Show choices",
    105: "Show scrolling text",
    108: "Comment",
    111: "Conditional branch",
    112: "Loop",
    113: "Break loop",
    115: "Exit event processing",
    117: "Call common event",
    118: "Label",
    119: "Jump to label",
    121: "Control switches",
    122: "Control variables",
    123: "Control self switch",
    124: "Control timer",
    125: "Change gold",
    126: "Change items",
    127: "Change weapons",
    128: "Change armor",
    129: "Change party member",
    132: "Change battle BGM",
    133: "Change victory ME",
    134: "Change save access",
    135: "Change menu access",
    136: "Change encounter access",
    137: "Change formation access",
    138: "Change window color",
    201: "Transfer player",
    202: "Set vehicle location",
    203: "Set event location",
    204: "Scroll map",
    205: "Set movement route",
    206: "Get on/off vehicle",
    211: "Change transparency",
    212: "Show animation",
    213: "Show balloon icon",
    214: "Erase event",
    216: "Change player followers",
    217: "Gather followers",
    221: "Fade out screen",
    222: "Fade in screen",
    223: "Tint screen",
    224: "Flash screen",
    225: "Shake screen",
    230: "Wait",
    231: "Show picture",
    232: "Move picture",
    233: "Rotate picture",
    234: "Tint picture",
    235: "Erase picture",
    236: "Set weather",
    241: "Play BGM",
    242: "Fade out BGM",
    243: "Save BGM",
    244: "Resume BGM",
    245: "Play BGS",
    246: "Fade out BGS",
    249: "Play ME",
    250: "Play sound effect",
    251: "Stop sound effects",
    261: "Play movie",
    281: "Change tileset",
    282: "Change battleback",
    283: "Change parallax",
    284: "Get location information",
    301: "Battle processing",
    302: "Shop processing",
    303: "Name input processing",
    311: "Change HP",
    312: "Change MP",
    313: "Change state",
    314: "Recover all",
    315: "Change EXP",
    316: "Change level",
    317: "Change parameters",
    318: "Change skills",
    319: "Change equipment",
    320: "Change actor name",
    321: "Change actor class",
    322: "Change actor images",
    323: "Change vehicle image",
    324: "Change actor nickname",
    325: "Change actor profile",
    331: "Change enemy HP",
    332: "Change enemy MP",
    333: "Change enemy state",
    334: "Recover enemy all",
    335: "Enemy appears",
    336: "Transform enemy",
    337: "Show battle animation",
    339: "Force action",
    340: "Abort battle",
    351: "Open menu screen",
    352: "Open save screen",
    353: "Game over",
    354: "Return to title screen",
    355: "Script",
    356: "Plugin command",
    401: "Text line",
    402: "Choice branch",
    403: "Cancel branch",
    404: "End choices",
    405: "Scrolling text line",
    408: "Comment line",
    411: "Else branch",
    412: "End conditional branch",
    505: "Movement route command",
    601: "If win",
    602: "If escape",
    603: "If lose",
    604: "End battle branches",
    605: "Shop item",
    655: "Script continuation",
}

CONTINUATIONS = {
    101: (401, "Text"),
    105: (405, "Scrolling text"),
    108: (408, "Comment"),
    355: (655, "Script"),
}

TRIGGERS = {
    0: "Action button",
    1: "Player touch",
    2: "Event touch",
    3: "Autorun",
    4: "Parallel",
}


def readable_commands(commands):
    """Name commands and combine their continuation lines."""
    result = []
    i = 0

    while i < len(commands):
        command = commands[i]
        code = command.get("code")
        params = command.get("parameters", [])
        item = {
            "name": COMMAND_NAMES.get(code, f"Unknown command ({code})"),
            "code": code,
            "indent": command.get("indent"),
        }

        if code in CONTINUATIONS:
            continuation_code, text_label = CONTINUATIONS[code]
            parts = [str(params[0])] if params else []
            j = i + 1
            while j < len(commands) and commands[j].get("code") == continuation_code:
                line_params = commands[j].get("parameters", [])
                if line_params:
                    parts.append(str(line_params[0]))
                j += 1
            item[text_label] = "\n".join(parts)
            item["parameters"] = params
            i = j
        else:
            item["parameters"] = params
            i += 1

        if code in (231, 232) and len(params) > 1:
            item["picture_id"] = params[0]
            item["picture_name"] = params[1]

        result.append(item)

    return result


def escape(value):
    return html.escape(str(value), quote=True)


def pretty_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def required_switch(event):
    """Return a switch condition that can make an event page available."""
    for page in event.get("pages", []):
        conditions = page.get("conditions", {})
        if conditions.get("switch1Valid"):
            return conditions.get("switch1Id")
    return None


def activation_command(map_id, event):
    event_id = int(event["id"])
    x = int(event.get("x", 0))
    y = int(event.get("y", 0))
    switch_id = required_switch(event)
    switch_setup = (
        f"$gameSwitches.setValue({int(switch_id)},true);"
        if switch_id
        else ""
    )
    switch_refresh = "$gameMap.refresh();" if switch_id else ""

    return (
        "(()=>{"
        f"const m={int(map_id)},e={event_id},x={x},y={y};"
        f"{switch_setup}"
        "const start=()=>{"
        f"{switch_refresh}"
        "const ev=$gameMap.event(e);"
        "if(!ev)throw new Error('Event '+e+' not found on map '+m);"
        "ev.start()"
        "};"
        "if($gameMap.mapId()===m){start();return}"
        "$gamePlayer.reserveTransfer(m,x,y,2,0);"
        "let tries=0;"
        "const timer=setInterval(()=>{"
        "if($gameMap.mapId()===m&&!$gamePlayer.isTransferring()){"
        "clearInterval(timer);start();return"
        "}"
        "if(++tries>=600){clearInterval(timer);"
        "throw new Error('Timed out waiting for map '+m)}"
        "},100)"
        "})()"
    )


def render_command(command, number):
    extra = ""
    if "picture_name" in command:
        extra = (
            f'<span class="picture">Picture {escape(command["picture_id"])}: '
            f'{escape(command["picture_name"])}</span>'
        )

    text_blocks = []
    for key in ("Text", "Scrolling text", "Comment", "Script"):
        if key in command:
            text_blocks.append(
                f'<pre class="text-block">{escape(command[key])}</pre>'
            )

    params = command.get("parameters", [])
    if params:
        text_blocks.append(
            '<details class="parameters"><summary>Parameters</summary>'
            f'<pre>{escape(pretty_json(params))}</pre></details>'
        )

    return (
        '<li class="command">'
        f'<div><span class="command-number">{number:04}</span> '
        f'<strong>{escape(command["name"])}</strong> '
        f'<code>code {escape(command.get("code"))}</code> '
        f'<span class="indent">indent {escape(command.get("indent"))}</span> '
        f'{extra}</div>{"".join(text_blocks)}</li>'
    )


def render_event(event, map_id):
    event_id = escape(event.get("id", "?"))
    name = escape(event.get("name", "(unnamed)"))
    x = escape(event.get("x", "?"))
    y = escape(event.get("y", "?"))
    command = escape(activation_command(map_id, event))
    search_text = escape(pretty_json(event))
    pages_html = []

    for page_number, page in enumerate(event.get("pages", []), start=1):
        trigger = TRIGGERS.get(page.get("trigger"), "Unknown")
        setup = {key: value for key, value in page.items() if key != "list"}
        commands = readable_commands(page.get("list", []))
        command_html = "\n".join(
            render_command(item, number)
            for number, item in enumerate(commands)
        )
        pages_html.append(
            '<details class="page">'
            f'<summary>Page {page_number} — {escape(trigger)} trigger</summary>'
            '<details class="setup"><summary>Page settings and conditions</summary>'
            f'<pre>{escape(pretty_json(setup))}</pre></details>'
            f'<ol class="commands">{command_html}</ol></details>'
        )

    switch_id = required_switch(event)
    switch_note = (
        f"Sets switch {switch_id} ON to satisfy an event-page condition."
        if switch_id
        else "Does not change switches."
    )
    note = event.get("note", "")
    note_html = f'<p class="note">Note: {escape(note)}</p>' if note else ""
    return (
        f'<details class="event" data-search="{search_text}">'
        '<summary>'
        f'<span class="event-id">Event {event_id}</span> '
        f'<strong>{name}</strong> <span class="position">({x}, {y})</span>'
        '</summary>'
        '<div class="event-actions">'
        f'<button type="button" class="copy-command" data-command="{command}">'
        'Copy teleport + activate command</button>'
        f'<span class="hint">{escape(switch_note)} '
        'Requires an active, loaded game map; it cannot run from the title screen.</span>'
        '</div>'
        f'{note_html}{"".join(pages_html)}</details>'
    )


def make_html(map_data, map_id):
    metadata = {
        key: value
        for key, value in map_data.items()
        if key not in ("data", "events")
    }
    events = [event for event in map_data["events"] if event is not None]
    event_html = "\n".join(render_event(event, map_id) for event in events)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RPG Maker MV Map Events</title>
<style>
  :root {{ color-scheme: light dark; font-family: system-ui, sans-serif; }}
  body {{ max-width: 1100px; margin: 2rem auto; padding: 0 1rem; }}
  h1 {{ margin-bottom: .3rem; }}
  .hint, .position, .indent {{ color: #777; font-size: .9em; }}
  #search {{ box-sizing: border-box; width: 100%; padding: .8rem; margin: 1rem 0 .4rem; }}
  #count {{ margin: .4rem 0 1rem; }}
  .event, .page {{ border: 1px solid #8886; border-radius: 6px; margin: .5rem 0; padding: .7rem; }}
  .event > summary, .page > summary {{ cursor: pointer; }}
  .event-id {{ font-weight: bold; margin-right: .4rem; }}
  .page {{ margin-left: 1rem; }}
  .event-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: .7rem; margin: .8rem 0; }}
  button {{ padding: .5rem .8rem; cursor: pointer; }}
  .setup, .parameters {{ margin: .7rem 0; }}
  pre {{ overflow-x: auto; white-space: pre-wrap; overflow-wrap: anywhere; padding: .7rem; background: #8881; }}
  .commands {{ padding-left: 3.5rem; }}
  .command {{ padding: .5rem 0; border-bottom: 1px solid #8883; }}
  .command-number, code, .picture {{ font-family: ui-monospace, monospace; }}
  .picture {{ margin-left: .5rem; }}
  .text-block {{ margin: .4rem 0; }}
  #no-results {{ display: none; }}
</style>
</head>
<body>
<h1>RPG Maker MV Map Events</h1>
<p class="hint">Search event names, dialogue, image names, conditions, or command parameters.
The tile layer is omitted because it contains only tile IDs.</p>
<details><summary>Map metadata (map ID {map_id})</summary>
<pre>{escape(pretty_json(metadata))}</pre></details>
<label for="search">Find events</label>
<input id="search" type="search" placeholder="Type to filter events…" autocomplete="off">
<div id="count"></div>
<p id="no-results">No matching events.</p>
<main id="events">
{event_html}
</main>
<script>
  const search = document.getElementById("search");
  const events = [...document.querySelectorAll(".event")];
  const count = document.getElementById("count");
  const noResults = document.getElementById("no-results");

  function filterEvents() {{
    const terms = search.value.toLocaleLowerCase().trim().split(/\\s+/).filter(Boolean);
    let visible = 0;
    for (const event of events) {{
      const haystack = event.dataset.search.toLocaleLowerCase();
      const matches = terms.every(term => haystack.includes(term));
      event.hidden = !matches;
      if (search.value.trim()) event.open = matches;
      visible += matches ? 1 : 0;
    }}
    count.textContent = `${{visible}} of ${{events.length}} events`;
    noResults.style.display = visible === 0 ? "block" : "none";
  }}

  async function copyCommand(button) {{
    const text = button.dataset.command;
    try {{
      await navigator.clipboard.writeText(text);
    }} catch (error) {{
      const textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      const copied = document.execCommand("copy");
      textarea.remove();
      if (!copied) throw error;
    }}
    const original = button.textContent;
    button.textContent = "Copied!";
    setTimeout(() => button.textContent = original, 1500);
  }}

  search.addEventListener("input", filterEvents);
  document.querySelectorAll(".copy-command").forEach(button => {{
    button.addEventListener("click", () => copyCommand(button).catch(error => {{
      console.error("Could not copy the command:", error);
      button.textContent = "Copy failed — check browser permissions";
    }}));
  }});
  filterEvents();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="RPG Maker MV map JSON file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("map-events.html"),
        help="HTML output file (default: map-events.html)",
    )
    parser.add_argument(
        "--map-id",
        type=int,
        help="Map ID; inferred from a filename like Map022.json if omitted",
    )
    args = parser.parse_args()

    try:
        with args.input.open(encoding="utf-8") as source:
            map_data = json.load(source)
    except OSError as error:
        parser.error(f"Cannot read input file: {error}")
    except json.JSONDecodeError as error:
        parser.error(
            f"Invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}"
        )

    if not isinstance(map_data, dict) or not isinstance(map_data.get("events"), list):
        parser.error("Input does not look like an RPG Maker MV map (missing events list)")

    map_id = args.map_id
    if map_id is None:
        match = re.search(r"Map(\d+)", args.input.name, re.IGNORECASE)
        if not match:
            parser.error("Cannot infer map ID; provide it with --map-id")
        map_id = int(match.group(1))

    try:
        args.output.write_text(make_html(map_data, map_id), encoding="utf-8")
    except OSError as error:
        parser.error(f"Cannot write output file: {error}")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
