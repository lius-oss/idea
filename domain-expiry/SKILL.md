---
name: domain-expiry
description: Query domain registration expiry dates and registration metadata. Use when a user asks to check when one or more domains expire, verify domain renewal deadlines, inspect domain status/registrar information, or compare expiry dates across domains.
---

# Domain Expiry

## Overview

Use this skill to query domain expiry information from authoritative RDAP services. Prefer RDAP over scraping registrar pages because RDAP is structured, source-attributable, and works across many TLDs.

## Quick Start

Run the bundled script from this skill directory:

```bash
python scripts/check_domain_expiry.py example.com openai.com
```

For structured output:

```bash
python scripts/check_domain_expiry.py example.com --json
```

The script uses the IANA RDAP bootstrap (`https://data.iana.org/rdap/dns.json`) to find the correct RDAP server for each TLD, then reads domain `events` whose action indicates expiration/expiry.

## Workflow

1. Normalize user input into bare domain names.
   - Accept URLs, but query only the hostname.
   - Remove trailing dots and lowercase the hostname.
2. Query with `scripts/check_domain_expiry.py`.
3. Report the expiry date exactly as returned by RDAP, including timezone when present.
4. Include the RDAP source URL in the answer so the result is auditable.
5. If RDAP does not provide an expiry event, say that the expiry date was not provided by RDAP rather than guessing.
6. If the domain is not found or the TLD has no RDAP server, report the error and suggest checking the registrar/registry manually.

## Interpreting Results

- `expiry_date` is the best available expiration-related event date returned by RDAP.
- `status` contains EPP status codes such as `active`, `client transfer prohibited`, or similar registry-specific values.
- `registrar` is included when RDAP exposes a registrar entity.
- Multiple expiration-related events may appear; inspect `expiry_events` in `--json` output when a user needs detail.

## Caveats

- Some registries redact or omit expiry information in RDAP.
- Some ccTLDs have limited or non-standard RDAP data.
- RDAP data can lag registrar dashboards; for high-stakes renewals, recommend confirming with the registrar account.
- Do not present an inferred date as authoritative unless it appears in RDAP or another cited source.
