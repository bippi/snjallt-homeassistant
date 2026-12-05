# Snjallt.is for Home Assistant

See and control your Snjallt.is hot tub controller from Home Assistant, over your home Wi-Fi.
No cloud, no account, no password.

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=einarlogie&repository=snjallt-homeassistant&category=integration)
[![Set up Snjallt.is](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=snjallt)

## What it does

Home Assistant gets what a phone on your Wi-Fi gets from the wall display, and nothing more.
Every press goes through the controller's own safety logic, exactly like pressing the button
on the wall. Home Assistant never talks to the relays or valves directly.

Each tub shows up as its own device, named the way your installer named it on the display:

| Type | Entities |
|---|---|
| Sensors | Phase, tub temperature, flow temperature, fill started, last fill completed |
| Binary sensors | Water flowing, controller connected |
| Number | Target temperature (limited to the range set on the display) |
| Buttons | Fill, drain, stop flow, continue / acknowledge, heat now, cancel heat now |

A button is only available when the display offers that action right now, the same as on the
phone page. Updates arrive live, with no polling delay.

## Install

1. Click **Open Marketplace repository** above. On Home Assistant 2026.11 or newer this opens the built-in
   **Marketplace**; on older versions it opens [HACS](https://hacs.xyz), which you need to
   install first. Snjallt.is is in the default catalog, so you can also just search for it
   there.
2. Download **Snjallt.is** and restart Home Assistant.
3. Your display should appear under **Settings > Devices & services** as *Discovered*. If it
   does not, click **Set up Snjallt.is** above and enter the display's IP address or
   `.local` name.

Home Assistant and the display must be on the same network.

## Good to know

- Automations can start a fill or a drain when nobody is at the tub, the same as a phone on
  your Wi-Fi can. The controller's overheat, sensor-fault and fill-time guards still apply.
- If you add a second tub on the display later, reload the integration to see it.
- Traffic is plain HTTP on your local network, the same as the display's phone page.

## Dashboard

Once a display is set up, **Hot tub** (*Pottur* when Home Assistant is in Icelandic) appears in
the sidebar by itself. There is nothing to configure: it finds your tubs and shows, one tab per
tub, the status as the display words it, tub and flow temperature, the target temperature with
+/− buttons, the display's actions (only when the display offers them, with a confirmation
before fill and drain) and 24 hours of history.

It is built fresh each time it opens, so renaming a tub or adding a second one just shows up.
It never touches your own dashboards.

It is on by default. Untick **Show the tub dashboard in the sidebar** when adding the display, or
change it any time under **Settings > Devices & services > Snjallt.is > Configure** (⚙). Each
user can also hide it from just their own sidebar, and it goes away when the integration is
removed.

## Uppsetning á íslensku

Smelltu á **Open Marketplace repository** hér að ofan (opnar Marketplace í Home Assistant 2026.11 og nýrra), settu upp
**Snjallt.is** og endurræstu Home Assistant. Skjárinn birtist þá undir **Settings > Devices &
services**. Viðmótið í Home Assistant er á íslensku ef Home Assistant er stillt á íslensku.

**Mælaborð:** Þegar skjánum hefur verið bætt við birtist **Pottur** sjálfkrafa í hliðarstikunni,
með flipa fyrir hvern pott: stöðu, hita, óskahita, aðgerðir og sögu. Það þarf ekkert að stilla.
Viljirðu það ekki, taktu hakið úr **Sýna pottamælaborð í hliðarstiku** þegar skjánum er bætt við,
eða breyttu því hvenær sem er undir **Stillingar > Tæki og þjónustur > Snjallt.is > Stilla** (⚙).

## Releasing

1. Bump `version` in `custom_components/snjallt/manifest.json`.
2. Commit, then tag with the same number: `git tag v0.1.1 && git push --tags`.
3. The release workflow checks the tag, zips the integration and publishes a GitHub release,
   which the Marketplace (or HACS) offers as an update.
