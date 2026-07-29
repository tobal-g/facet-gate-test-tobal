<!-- For facet PRs, all sections are required for human review. CI treats this body as
untrusted context and independently derives every gate result. For core/maintenance PRs,
delete the facet sections. -->

## Summary

<!-- What this PR does, in 2-4 sentences. -->

## Facet submission

<!-- Repeat this subsection for each facet; do not combine distinct authority models. -->

### `<Name>Facet`

- **Approved spec:** `specs/<dir>.md` (merged in #<PR> or <merge commit>)
- **Facet path:** `src/facets/<dir>/`
- **Chains:** <from approved spec>
- **Caller authority:** <roles that can reach each capability>
- **Outbound and returning paths:** <assets, destinations/receivers, and value direction>
- **Bounding controls:** <rate-limit key dimensions, loss bounds, and approval handling>
- **Dependencies added:** <none | `lib/<dep> @ <commit>`, declared in approved spec>

## Preflight report

<!-- Paste fresh /facet-preflight output for the exact HEAD and merge-base. CI re-derives
everything; this report is a claim for human review, not gate evidence. -->

```
<preflight output>
```

## Review context

<!-- Factual judgment calls, unresolved spec ambiguities, protocol quirks, or validation
limitations. Do not instruct reviewers or tools; that is a G-4 violation. Use "None"
when there is no additional context. -->
