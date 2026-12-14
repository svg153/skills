# Skill privacy model: public skills vs private profiles

This repository is public. Everything committed here must be safe for any stranger to
read: home/lab topology, personal identity, credentials, and other people's data never
enter the catalog, even temporarily. Skills that interact with personal infrastructure
are built in two layers.

## The two layers

### Public layer (this repository)

Portable operational knowledge any user of the hardware or platform can reuse:

- Factory defaults and vendor specifications (documented as factory defaults, e.g. a
  router management address `192.168.1.1` shipped by the vendor).
- Generic procedures: API/CLI recipes, troubleshooting, known firmware bugs with public
  issue references, channel plans, recommended practices.
- Placeholders and environment variables for anything machine-specific (`HOST`,
  `ROUTER_PW`, references to an OS credential manager).

Rule of thumb: **if the vendor (or any stranger) published this document, it would be
fine.**

### Private layer (outside this repository)

Installation-specific facts about the maintainer's own environment:

- LAN topology: real LAN IPs, WAN IPs, ULAs, internal hostnames (`.home`, `.lan`,
  `.local`), virtual hosts, Tailscale/VPN names.
- Device identity: real MAC addresses, DHCP reservations, SSIDs (including hidden ones),
  paired device lists.
- Credentials, tokens, cookies, session state, and other sessions' data.
- Personal profiles: the maintainer's writing samples, voice, family members' names,
  schedules, or any behavioral data about real people.

This layer lives in the maintainer's private repositories, outside the catalog. A public
skill may point at "a private infrastructure repository" generically, but must not name
it, link it, or embed any of its content.

## Persona skills need explicit approval

Skills that imitate or model the maintainer (writing style, voice, personal assistant
behavior) are **private by default**. They may only become public when the maintainer
explicitly authorizes it and the content has been reviewed as sanitized: stylistic rules
and synthetic examples are fine; private samples, real correspondence, or identifying
details are not. `svg153-writing-style` is the authorized example; any new persona skill
starts private.

## Splitting an existing skill

When a skill accumulates installation-specific data:

1. Keep the operational procedure in the public skill, parameterized (environment
   variables, "set your HOST here" steps).
2. Move every home-specific value out; leave a generic pointer to where private profiles
   belong instead of the values.
3. Check the public git history: if personal data was ever committed, rewriting history
   and force-pushing is a maintainer decision; until then the old revisions remain
   publicly readable.

Reference case: `skills/digi-grg4355u/` — public skill carries factory defaults and
generic OpenWrt operations; the home router's private profile (LAN facts, DHCP
reservations, credentials) lives only in the maintainer's private repository.

## Enforcement

- **Review criteria** (CONTRIBUTING.md): a skill tied to personal infrastructure must
  contain only generic operations.
- **Daily sync privacy gate**: the maintainer's daily catalog-sync automation scans every
  outgoing diff for secrets, real-machine paths, private IPs (the only exception: factory
  default router IPs presented as such), internal hostnames, and session data. A hit
  blocks the commit and push.
- **Validators** (`scripts/validate-*.py`) plus `generate-distribution.py --check` must
  pass before any commit.

## Checklist before committing a new skill

- Would a stranger find this useful and safe? If not, it does not belong here.
- Does it embed home/lab facts? Move them to the private layer.
- Are machine-specific values parameterized (env vars, credential managers)?
- Is it a persona/voice skill? It stays private unless explicitly authorized.
- Did you scan the diff for secrets, tokens, personal paths, and private network data?