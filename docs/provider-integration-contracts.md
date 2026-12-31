# Provider-neutral integration contracts

This contract family covers five distinct provider categories without enabling live operations.

- **OWNr/business registration:** describes commercial incorporation and compliance assistance. It is not the legal entity, an official registry, or legal advice. Jurisdiction coverage is a provider-reported capability and must be rechecked against current terms and official registries.
- **OpenAffiliate/Affitor:** stores public affiliate-program metadata and provenance. A registry entry marked unverified is not a verified commission, eligibility, or commercial agreement. Affiliate disclosure remains required.
- **Open Collective:** separates the platform, fiscal host, hosted project, and legal entity. A platform account is not proof of fiscal-host acceptance; fee and payout terms must be verified independently.
- **Bitbuy/CCXT:** historical API references and old CCXT issue reports do not prove a currently supported API. Read capabilities remain unknown until current provider documentation confirms them. Trading, deposits, withdrawals, and fund transfers are explicitly outside this contract.
- **IPFS/Filecoin/Lotus:** content addressing, storage markets, and node implementations are different layers. A CID is not a durability guarantee; a Filecoin deal is not implied by IPFS; Lotus is not itself an IPFS gateway. Publication and paid deals remain disabled.

All records are offline public-source metadata with access timestamps. No credentials, customer account data, legal filings, fundraising, payouts, trading, withdrawals, paid storage deals, or provider writes are supported.
