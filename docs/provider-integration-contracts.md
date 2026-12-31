# Provider-neutral integration contracts

This contract family covers five distinct provider categories without enabling live operations.

- **OWNr/business registration:** describes commercial incorporation and compliance assistance. It is not the legal entity, an official registry, or legal advice. Jurisdiction coverage is a provider-reported capability and must be rechecked against current terms and official registries.
- **OpenAffiliate/Affitor:** stores public affiliate-program metadata and provenance. A registry entry marked unverified is not a verified commission, eligibility, or commercial agreement. Affiliate disclosure remains required.
- **Open Collective:** separates the platform, fiscal host, hosted project, and legal entity. A platform account is not proof of fiscal-host acceptance; fee and payout terms must be verified independently.
- **Bitbuy/CCXT:** historical API references and old CCXT issue reports do not prove a currently supported API. Read capabilities remain unknown until current provider documentation confirms them. Trading, deposits, withdrawals, and fund transfers are explicitly outside this contract.
- **IPFS/Filecoin/Lotus:** content addressing, storage markets, and node implementations are different layers. A CID is not a durability guarantee; a Filecoin deal is not implied by IPFS; Lotus is not itself an IPFS gateway. Publication and paid deals remain disabled.

All records are offline public-source metadata with access timestamps. No credentials, customer account data, legal filings, fundraising, payouts, trading, withdrawals, paid storage deals, or provider writes are supported.

## Historical API evidence and source caveats

- Bitbuy's 2021 Passiv article describes a historical API-access discussion; it is not current API documentation.
- The historical Bitbuy API documentation URL currently redirects to the Bitbuy homepage in the research record.
- CCXT issue [#11865](https://github.com/ccxt/ccxt/issues/11865) was closed as a duplicate of [#9159](https://github.com/ccxt/ccxt/issues/9159); #9159 was closed in July 2025 after maintainers could not locate the relevant API interface/documentation. This historical issue state is not proof of current Bitbuy/CCXT support or non-support.
- The supplied [OWNr affiliate registry entry](https://github.com/Affitor/open-affiliate/blob/main/programs%2Fownr.yaml) is marked unverified; its commercial terms must not be represented as confirmed.
- Open Collective's [platform](https://opencollective.com/) and the [Open Source Collective](https://github.com/opencollective) fiscal-host organization are separate roles. Host acceptance and fees remain unknown until current host terms are checked.
