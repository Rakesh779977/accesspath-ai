# Contributing

1. Create a feature branch; do not commit `.env`, personal location data, or unreviewed images.
2. Add tests for route constraints, report moderation, and AI parsing changes.
3. Keep the route planner deterministic and explainable. AI-generated data must never silently overwrite verified accessibility facts.
4. Preserve uncertainty: unknown map tags are not proof of accessibility.
5. Run `cd backend && python -m pytest -q` and `cd frontend && npm run build` before opening a pull request.
6. For user-facing changes, consider keyboard access, screen-reader labels, contrast, reduced motion, and people using switch controls.

Do not submit real personal mobility histories, home addresses, or identifiable user photos in fixtures. Use synthetic or consented, appropriately anonymized test data.
