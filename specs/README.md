# Facet Integration Specs

An integration spec records the design agreement before implementation makes review
expensive. It is the preferred starting point for a new facet, not a substitute for code
review and not a retroactive process requirement for existing work.

## Lifecycle

1. Copy `TEMPLATE.md` to `specs/<dir>.md`.
2. Describe the protocol, functions, roles, assets, chains, rate-limit keys, receivers,
   approvals, trust assumptions, configuration order, failure modes, and recovery.
3. Open the spec as a focused PR so maintainers can resolve protocol and governance
   questions before implementation.
4. Build the facet from the agreed design and keep the spec current when the scope or
   security model changes.
5. In the implementation PR, link the spec and call out any intentional difference.

Maintainers may accept implementation and documentation in a different order when the
context warrants it, including pre-existing facets or explicitly scheduled follow-ups.
Discuss that normally in the PR; no special wording or separate policy change is
required.

## Frontmatter

`facet`, `dir`, `chains`, `integration_doc`, and `dependencies` provide a compact index
for authors, tooling, and reviewers. Keep them accurate:

- `facet`: implementation contract name
- `dir`: matching `src/facets/<dir>/` directory
- `chains`: deployment or fork-test targets
- `integration_doc`: expected integration documentation path
- `dependencies`: pinned external sources needed by the implementation

Frontmatter can support advisory tooling, but the substance of the spec and the current
code determine the review.
