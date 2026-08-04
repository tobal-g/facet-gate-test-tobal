function renderFacetGateComment(result) {
  const violations = result.violations ?? [];
  const notes = result.notes ?? [];
  const body = [
    '<!-- facet-gate-verdict -->',
    `## Facet Gate: ${violations.length === 0 ? 'PASS' : 'FAIL'}`,
    '',
  ];

  if (violations.length === 0) {
    body.push(`**Summary:** ${result.summary}`, '', '_No confirmed issues._');
  } else {
    for (const violation of violations) {
      body.push(`### ${violation.title}`, '', violation.description, '');
    }
    if (body.at(-1) === '') body.pop();
  }

  if (notes.length > 0) {
    body.push(
      '',
      '<details><summary>Unconfirmed notes</summary>',
      '',
      ...notes.map(note => `- ${note}`),
      '</details>',
    );
  }

  return body.join('\n');
}

module.exports = { renderFacetGateComment };

if (require.main === module) {
  const fs = require('node:fs');
  const input = process.argv[2] ? fs.readFileSync(process.argv[2], 'utf8') : fs.readFileSync(0, 'utf8');
  process.stdout.write(`${renderFacetGateComment(JSON.parse(input))}\n`);
}
