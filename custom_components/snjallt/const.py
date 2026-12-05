"""Constants for the Snjallt.is integration."""

DOMAIN = "snjallt"
MANUFACTURER = "Snjallt.is"
DEFAULT_PORT = 8080

# Config entry title when the display has no installer-set tub name.
DEFAULT_TITLE = "Snjallt.is"

# Fallback poll while the event stream is down. The stream is the primary update path.
POLL_INTERVAL_SECONDS = 30

# The actions Home Assistant exposes as buttons: the phone page's controls, nothing more.
# No toggle_cap and no custom-device or settings actions (ADR 016).
ACTIONS = ("fylla", "taema", "stop", "acknowledge", "hita_nuna", "hita_nuna_cancel")

TUBS = ("hot", "cold")

# Option: put the ready-made tub dashboard in the sidebar. On unless the user turns it off.
CONF_SHOW_DASHBOARD = "show_dashboard"
DEFAULT_SHOW_DASHBOARD = True
