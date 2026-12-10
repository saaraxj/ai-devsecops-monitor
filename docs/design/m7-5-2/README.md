# M7.5.2 review document

This folder contains a standalone design concept, not the production frontend.
It deliberately uses labelled example data and has no backend connections.

Read the [design specification](../../MILESTONE_7_5_2_DESIGN.md) for the page plan,
audit issue mapping, dependency decision, optional 21st search queries and
production preservation requirements.

From the repository root:

```sh
python -m http.server 5176 --bind 127.0.0.1 --directory docs/design/m7-5-2
```

Open `http://127.0.0.1:5176/`. Use the navigation and theme control, or select a
page with `?page=reports&theme=light`. Values for `page` are `home`, `process`,
`system`, `analytics`, `anomalies`, `investigation`, `reports` and `settings`.

The example home unavailable state is
`?page=home&theme=light&state=unavailable`.

Only browser-native HTML/CSS/JavaScript and inline SVG are used in this approval
document. Production retains React, TypeScript, Tailwind and Recharts. No design
service account, API key, install step or external asset is needed to review it.
The local port can be changed if occupied. Application setup remains unchanged.
