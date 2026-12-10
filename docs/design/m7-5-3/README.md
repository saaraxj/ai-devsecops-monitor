# M7.5.3 — Spectrum Console approval preview

Only Home, Application Monitoring and AI Investigation are revised in this
portable visual document. Dark/light and desktop/mobile are supported.
All data is labelled example data; no backend or AI provider is contacted.

From the repository root:

```sh
python -m http.server 5178 --bind 127.0.0.1 --directory docs/design/m7-5-3
```

Open `http://127.0.0.1:5178/`. Example parameters:

- `?page=home&theme=dark`
- `?page=process&theme=light`
- `?page=investigation&theme=dark`
- `?page=home&theme=light&state=unavailable`

Use another suitable local port if occupied. This review command does not change
the production startup workflow. Review the
[visual design specification](../../MILESTONE_7_5_3_VISUAL_REVIEW.md) for the
functionality/data contract, performance limits, font attribution and approval scope.

The only added visual asset is the locally served, 22KB Space Grotesk Latin
variable font, with its original SIL Open Font License. No runtime dependency,
manual font installation, account, API key or external design service is needed.

The production React/TypeScript/Tailwind/Recharts frontend remains unchanged.
