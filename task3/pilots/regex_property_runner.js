const fs = require('node:fs');
const { Parser } = require('/workspace/out/parser.js');

async function run() {
  const fc = await import('/opt/comp6710-tools/node_modules/fast-check/lib/fast-check.js');
  const parser = Object.create(Parser.prototype);
  const rows = [];
  const input = fc.oneof(fc.string(), fc.array(fc.constantFrom(...'.*+?^${}()|[]\\/\n'), {maxLength: 64}).map(a => a.join('')));
  const checks = [
    ['LiteralMatching', input, s => new RegExp('^(?:' + parser.escapeRegExp(s) + ')(?![\\s\\S])').test(s), 'Matches original literal'],
    ['ExactMatching', input, s => !new RegExp('^(?:' + parser.escapeRegExp(s) + ')(?![\\s\\S])').test(s + 'x'), 'Rejects appended character'],
    ['EmptyInput', fc.constant(''), s => parser.escapeRegExp(s) === '', 'Empty string']
  ];
  for (const [name, arbitrary, predicate, expected] of checks) {
    let i = 0;
    // Sample with fast-check, then evaluate every generated case independently.
    for (const value of fc.sample(arbitrary, {seed: 6710, numRuns: name === 'EmptyInput' ? 1 : 100})) {
      let passed = false, error = '', category = '';
      try { passed = predicate(value); if (!passed) { error = 'Property returned false'; category = 'PropertyViolation'; } }
      catch (e) { error = String(e).split('\n')[0]; category = 'Exception'; }
      rows.push({FilePath:'/workspace/src/parser.ts', TestCaseName:`escapeRegExp_${name}_${++i}`, FunctionName:'escapeRegExp', Status:passed?'Passed':'Failed', ExpectedValue:expected, ProvidedValue:JSON.stringify(value), ErrorMessage:error, FailureCategory:category, InputParamater:'input'});
    }
  }
  fs.writeFileSync('/tmp/comp6710-property-results.json', JSON.stringify(rows, null, 2));
  console.log(`[COMP6710] Property cases: ${rows.length}; failed: ${rows.filter(r=>r.Status==='Failed').length}`);
}
module.exports = {run};
