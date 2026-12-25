# Version 1.5 verification notes

- Preserves the six supplied assignment PDFs, 152 pages, 218 searchable chunks and 60 unique FAQ pairs. Education content is kept out of the policy corpus and benchmark.
- 100 separate learning articles cover accounts, deposits, loans, cards, payments, security and other banking topics. The nine-product loan catalog has six dated SBI loan-rate examples; there are also dated savings and fixed-deposit examples. Source links and dates are recorded. Neither the reference rates nor the education articles are live FinBase terms.
- 20 offline integration/regression test methods passed, including canonical routing for all 100 articles, loan application questions and misspellings, multi-product rate comparisons, specific FinBase policy rates/eligibility, external bank isolation, authentication and model-provider mocks.
- Loan center HTML IDs/navigation, JavaScript syntax, and calculator computation checked. Calculator cases: ₹500,000 at 10% for 60 months produces monthly ₹10,624 (rounded) and aggregate ₹637,411 (rounded), zero-interest ₹1,000 for 10 months gives ₹100/month, and invalid amounts show a validation message.
- Browser end-to-end check was attempted, but the installed Chromium launcher could not find its executable. Visual and interaction testing in a real browser on the user's computer is still required.
- No live model API request performed using real credentials. Local learning paths are independent of a configured provider.
- General banking education is not exhaustive, personalized advice, an approval, live account access or a current quotation. Rates, eligibility and fees change. SQLite account persistence depends on hosting configuration, and this demo's authentication does not include email verification or recovery.
- Updated delivery is a fresh ZIP for the user's existing GitHub/Render deployment. No push or redeploy has been made by the assistant.
