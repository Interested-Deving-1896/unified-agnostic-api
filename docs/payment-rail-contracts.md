# Canadian RTR provider-neutral reference contracts

These contracts are deliberately descriptive and offline. They model four separate layers:

1. `payments.rail-profile.v1` — the national rail/system and its published properties.
2. `payments.participant-profile.v1` — an institution's role in the rail, including direct versus indirect settlement participation and any separately evidenced settlement agent.
3. `payments.transfer-capability.v1` — provider- and direction-specific consumer product eligibility, availability, and limits.
4. `payments.provider-channel.v1` — the documented channel type and explicitly permitted/denied operations.

## KOHO evidence treatment

The fixture records KOHO Financial Inc. as institution 706 and an indirect settlement participant, based on Payments Canada public participant information. It records KOHO's published consumer transfer eligibility separately from rail membership. The partner/developer API status remains unverified; a public GitHub organization or consumer RTR feature is not evidence of an API.

Unknown limits remain `unknown`; they must not be inferred. The consumer transfer guide says submitted transfers cannot be cancelled/reversed, and eligibility/institution availability is conditional. Effective dates and source access times must be refreshed before operational use.

## Safety boundary

- No customer account/transit numbers, balances, transaction histories, credentials, or personally identifying records.
- No app automation, account linking, payment initiation, cancellation, fund movement, or settlement.
- No route or capability is enabled by adding a fixture.
- These are not financial advice, provider certification, or a claim of universal eligibility.

Run `python3 tests/test-payment-rail-contracts.py` for offline fixture assertions. The schema uses JSON Schema Draft 2020-12; CI validates its structure and the fixture invariants.
