# Decisions

The full question-and-answer record is in [Prompts/ToDo.md](../Prompts/ToDo.md). Key points:

- Name: Starfall (codename; public name to be cleared later).
- Python 3.14 for engine and Lambdas; deploy to AWS only once Lambda supports 3.14.
- Async turns, creator-set deadline of 1–30 days; missed turn = kicked; creator sets kicked-player handling and rejoin count (default 0).
- AI players fill seats; difficulty set per seat by creator (or random).
- Fog of war enforced server-side; combat dice rolled server-side and logged.
- Cognito (email/password first); roles player / creator / admin.
- No LocalStack; storage interface; pytest, Vitest, Playwright.
- Public repo: copyrighted originals and derived digests stay local (gitignored). Own art and own rules text.
