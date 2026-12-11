# MathMentor frontend

Requires Node.js 22.13+ and npm. Run from `frontend/`:

```sh
npm ci
npm run dev
```

Open `http://localhost:5173`. Copy `.env.example` to `.env.local` to override defaults, then restart Vite.

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_URL` | `http://localhost:8000` | Base URL for `/health`, `/problems`, `/problems/:id`, `/problems/:id/solution`, and `/chat`. Allow frontend origin in backend CORS. |
| `VITE_USE_MOCK` | `false` | Set to `true` for local fixtures and simulated chat without a backend. Keep `false` for real API and production builds without fixtures. |

Mock mode: add `?chaos=1` to a page URL to give list, chat, and solution requests a 20% chance of failure. Add `?debug=1` to `/learn` or `/summary` to show tutor reply source and flags.

Name, avatar, full transcript, and practice state stay in this browser's `mm_` localStorage keys. Chat requests send the full conversation up to the backend's 64-message limit. Longer rounds send the opener and latest 63 messages; the transcript stays complete. Hint requests are not messages. If refresh interrupts a turn, use **Retry** to resend it without adding a duplicate student message. After a checked answer attempt, **View solution** fetches worked steps on demand without changing the round or score. The ticket stays with the local round; the solution itself is not persisted or shown in the summary.

```sh
npm run check
npm run build
npm run preview
```

Deploy `dist/` with an SPA fallback to `index.html` for client routes. For a manual check, try the flow at 360, 768, and 1280 px: save a name, choose a topic and difficulty, send a message, request a hint, refresh, skip or solve, then open a review and its transcript. Use Tab, Shift+Tab, Enter, and Escape to check forms and dialogs.
