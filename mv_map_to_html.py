#!/usr/bin/env python3
"""Convert RPG Maker MV map or common-event JSON into searchable HTML."""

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

COMMON_EVENT_TRIGGERS = {
    0: "Manual (no automatic trigger)",
    1: "Autorun",
    2: "Parallel",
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


def describe_command(command, map_names):
    """Translate commonly confusing numeric command parameters into plain language."""
    code = command.get("code")
    params = command.get("parameters", [])

    if code == 121 and len(params) >= 3:
        first, last, operation = params[:3]
        action = {0: "turn ON", 1: "turn OFF"}.get(
            operation, f"use unknown operation {operation}"
        )
        if first == last:
            target = f"Switch #{first}"
            detail = f"Only Switch #{first} is affected."
        else:
            target = f"Switches #{first} through #{last}"
            detail = f"The range is inclusive: {first}, {first + 1}, ... {last}."
        return [
            f"{action.capitalize()} {target}.",
            detail,
            f"Raw parameters: start switch {first}, end switch {last}, operation {operation}.",
        ]

    if code == 201 and len(params) >= 6:
        designation, map_value, x_value, y_value, direction, fade = params[:6]
        if designation == 0:
            map_id, x, y = map_value, x_value, y_value
            map_name = map_names.get(map_id)
            destination = (
                f"Map {map_id} ({map_name})" if map_name else f"Map {map_id}"
            )
            location = f"{destination}, tile ({x}, {y})"
            designation_text = "Destination is specified directly in this command."
        elif designation == 1:
            location = (
                f"map ID from Variable #{map_value}, "
                f"X from Variable #{x_value}, Y from Variable #{y_value}"
            )
            designation_text = "Destination coordinates are read from variables at runtime."
        else:
            return [f"Unknown destination designation type: {designation}."]

        directions = {
            0: "keep the player's current direction",
            2: "face down",
            4: "face left",
            6: "face right",
            8: "face up",
        }
        fades = {0: "fade to black", 1: "fade to white", 2: "no fade"}
        direction_text = directions.get(direction, f"use unknown direction {direction}")
        fade_text = fades.get(fade, f"use unknown fade type {fade}")
        return [
            f"Transfer the player to {location}.",
            f"On arrival, {direction_text}; transition: {fade_text}.",
            designation_text,
            (
                "Raw parameters: "
                f"designation={designation}, map={map_value}, X={x_value}, "
                f"Y={y_value}, direction={direction}, fade={fade}."
            ),
        ]

    return []


def describe_conditions(conditions):
    """Convert event-page condition flags into concise readable requirements."""
    descriptions = []
    for number in (1, 2):
        if conditions.get(f"switch{number}Valid"):
            switch_id = conditions.get(f"switch{number}Id")
            descriptions.append(f"Switch #{switch_id} must be ON.")
    if conditions.get("variableValid"):
        variable_id = conditions.get("variableId")
        value = conditions.get("variableValue")
        descriptions.append(f"Variable #{variable_id} must be at least {value}.")
    if conditions.get("selfSwitchValid"):
        channel = conditions.get("selfSwitchCh")
        descriptions.append(f"Self Switch {channel} must be ON.")
    if conditions.get("itemValid"):
        item_id = conditions.get("itemId")
        descriptions.append(f"Party must possess Item #{item_id}.")
    if conditions.get("actorValid"):
        actor_id = conditions.get("actorId")
        descriptions.append(f"Actor #{actor_id} must be in the party.")
    return descriptions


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


def common_event_command(event):
    event_id = int(event["id"])
    trigger = int(event.get("trigger", 0))

    if trigger == 0:
        return f"$gameTemp.reserveCommonEvent({event_id});", (
            "Queues this common event to run on the active map."
        )

    switch_id = int(event.get("switchId", 0))
    if switch_id:
        return (
            f"$gameSwitches.setValue({switch_id},true);$gameMap.refresh();",
            f"Turns switch {switch_id} ON to activate this common event.",
        )

    return (
        f"$gameTemp.reserveCommonEvent({event_id});",
        "Queues this common event because it has no activation switch.",
    )


def render_command(command, number, map_names):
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

    explanation = describe_command(command, map_names)
    if explanation:
        items = "".join(f"<li>{escape(line)}</li>" for line in explanation)
        text_blocks.append(f'<ul class="interpretation">{items}</ul>')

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


def render_event(event, map_id=None, common_event=False, map_names=None):
    map_names = map_names or {}
    event_id = escape(event.get("id", "?"))
    name = escape(event.get("name", "(unnamed)"))
    if common_event:
        raw_command, action_note = common_event_command(event)
        event_pages = [{
            "trigger": event.get("trigger"),
            "switchId": event.get("switchId"),
            "list": event.get("list", []),
        }]
        event_label = "Common event"
        position = ""
        button_label = "Copy activate command"
    else:
        raw_command = activation_command(map_id, event)
        action_note = (
            f"Sets switch {required_switch(event)} ON to satisfy an event-page condition."
            if required_switch(event)
            else "Does not change switches."
        )
        event_pages = event.get("pages", [])
        event_label = "Event"
        position = (
            f' <span class="position">({escape(event.get("x", "?"))}, '
            f'{escape(event.get("y", "?"))})</span>'
        )
        button_label = "Copy teleport + activate command"
    command = escape(raw_command)
    search_text = escape(pretty_json(event))
    pages_html = []

    for page_number, page in enumerate(event_pages, start=1):
        trigger_names = COMMON_EVENT_TRIGGERS if common_event else TRIGGERS
        trigger = trigger_names.get(page.get("trigger"), "Unknown")
        setup = {key: value for key, value in page.items() if key != "list"}
        commands = readable_commands(page.get("list", []))
        conditions = describe_conditions(page.get("conditions", {}))
        conditions_html = ""
        if conditions:
            condition_list = "".join(
                f"<li>{escape(condition)}</li>" for condition in conditions
            )
            conditions_html = (
                '<div class="page-conditions"><strong>Page requirements</strong>'
                f'<ul class="interpretation">{condition_list}</ul></div>'
            )
        command_html = "\n".join(
            render_command(item, number, map_names)
            for number, item in enumerate(commands)
        )
        pages_html.append(
            '<details class="page">'
            f'<summary>Page {page_number} — {escape(trigger)} trigger</summary>'
            f'{conditions_html}'
            '<details class="setup"><summary>Page settings and conditions</summary>'
            f'<pre>{escape(pretty_json(setup))}</pre></details>'
            f'<ol class="commands">{command_html}</ol></details>'
        )

    note = event.get("note", "")
    note_html = f'<p class="note">Note: {escape(note)}</p>' if note else ""
    return (
        f'<details class="event" data-search="{search_text}">'
        '<summary>'
        f'<span class="event-id">{event_label} {event_id}</span> '
        f'<strong>{name}</strong>{position}'
        '</summary>'
        '<div class="event-actions">'
        f'<button type="button" class="copy-command" data-command="{command}">'
        f'{button_label}</button>'
        f'<span class="hint">{escape(action_note)} '
        'Requires an active, loaded game; it cannot run from the title screen.</span>'
        '</div>'
        f'{note_html}{"".join(pages_html)}</details>'
    )


def make_html(data, kind, map_id=None, map_names=None):
    map_names = map_names or {}
    if kind == "map":
        metadata = {
            key: value for key, value in data.items() if key not in ("data", "events")
        }
        events = [event for event in data["events"] if event is not None]
        event_html = "\n".join(
            render_event(event, map_id, map_names=map_names) for event in events
        )
        current_map_name = data.get("displayName") or map_names.get(map_id)
        map_label = (
            f"Map {map_id} — {current_map_name}"
            if current_map_name
            else f"Map {map_id}"
        )
        title = f"RPG Maker MV {map_label} Events"
        metadata_title = f"Map metadata ({map_label})"
        intro = (
            "Search event names, dialogue, image names, conditions, or command "
            "parameters. Control Switches and Transfer Player commands include "
            "plain-language explanations. The tile layer is omitted because it "
            "contains only tile IDs."
        )
    else:
        events = [event for event in data if event is not None]
        event_html = "\n".join(
            render_event(event, common_event=True, map_names=map_names)
            for event in events
        )
        title = "RPG Maker MV Common Events"
        metadata = {"common_event_count": len(events)}
        metadata_title = "Common event database"
        intro = (
            "Search common event names, dialogue, image names, conditions, or "
            "command parameters."
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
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
  .interpretation {{ margin: .5rem 0; }}
  .page-conditions {{ margin: .7rem 0; }}
  .command-number, code, .picture {{ font-family: ui-monospace, monospace; }}
  .picture {{ margin-left: .5rem; }}
  .text-block {{ margin: .4rem 0; }}
  #no-results {{ display: none; }}
</style>
</head>
<body>
<h1>{escape(title)}</h1>
<p class="hint">{escape(intro)}</p>
<details><summary>{escape(metadata_title)}</summary>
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
    parser.add_argument("input", type=Path, help="RPG Maker MV map or CommonEvents JSON file")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="HTML output file (default: <input-name>-events.html)",
    )
    parser.add_argument(
        "--kind",
        choices=("auto", "map", "common-events"),
        default="auto",
        help="Input type (default: infer from JSON structure)",
    )
    parser.add_argument(
        "--map-id",
        type=int,
        help="Map ID; inferred from a filename like Map022.json if omitted",
    )
    parser.add_argument(
        "--map-infos",
        type=Path,
        help="RPG Maker MapInfos.json; auto-detected beside the input if present",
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

    kind = args.kind
    if kind == "auto":
        if isinstance(map_data, dict) and isinstance(map_data.get("events"), list):
            kind = "map"
        elif isinstance(map_data, list):
            kind = "common-events"
        else:
            parser.error("Could not infer input type: expected a map object or common-event array")

    map_id = args.map_id
    if kind == "map" and (
        not isinstance(map_data, dict) or not isinstance(map_data.get("events"), list)
    ):
        parser.error("Map input must be an object containing an events list")
    if kind == "common-events" and not isinstance(map_data, list):
        parser.error("Common-events input must be a JSON array")
    if kind == "map" and map_id is None:
        match = re.search(r"Map(\d+)", args.input.name, re.IGNORECASE)
        if not match:
            parser.error("Cannot infer map ID; provide it with --map-id")
        map_id = int(match.group(1))
    if kind == "common-events" and map_id is not None:
        parser.error("--map-id only applies to map input")

    map_infos_path = args.map_infos
    if map_infos_path is None:
        candidate = args.input.parent / "MapInfos.json"
        if candidate.is_file():
            map_infos_path = candidate

    map_names = {}
    if map_infos_path is not None:
        try:
            with map_infos_path.open(encoding="utf-8") as source:
                map_infos = json.load(source)
        except OSError as error:
            parser.error(f"Cannot read map info file: {error}")
        except json.JSONDecodeError as error:
            parser.error(
                f"Invalid MapInfos JSON at line {error.lineno}, "
                f"column {error.colno}: {error.msg}"
            )
        if not isinstance(map_infos, list):
            parser.error("MapInfos.json must contain a JSON array")
        for index, info in enumerate(map_infos):
            if isinstance(info, dict) and info.get("name"):
                map_names[index] = info["name"]

    output_path = args.output or args.input.with_name(f"{args.input.stem}-events.html")

    try:
        output_path.write_text(
            make_html(map_data, kind, map_id, map_names), encoding="utf-8"
        )
    except OSError as error:
        parser.error(f"Cannot write output file: {error}")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
