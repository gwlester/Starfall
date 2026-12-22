# Risks

| Risk | Mitigation |
|---|---|
| Copyright/trademark on original game | Own art, own text, neutral name; originals kept out of repo; clear before any public release |
| Lambda lacks Python 3.14 | Stay local until supported |
| AWS cost creep | $10/month budget alarm, on-demand DynamoDB, HTTP API |
| Rules ambiguity (OCR typos in rules PDF) | Errata list for owner to rule on |
| Engine changes breaking running games | Record `engine_version` per game |
