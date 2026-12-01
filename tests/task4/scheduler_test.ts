import * as fc from 'fast-check';

async function exercise(s: fc.Scheduler, safe: boolean) {
  let balance = 0;
  async function increment() {
    const snapshot = balance;
    await s.schedule(Promise.resolve(), 'increment checkpoint');
    balance = safe ? balance + 1 : snapshot + 1;
  }
  const operations = [increment(), increment()];
  await s.waitAll();
  await Promise.all(operations);
  return balance === 2;
}

async function main() {
  for (const safe of [false, true]) {
    const result = await fc.check(fc.asyncProperty(fc.scheduler(), s => exercise(s, safe)), { seed: 6710, numRuns: 100 });
    console.log(JSON.stringify({ implementation: safe ? 'safe' : 'unsafe', failed: result.failed, numRuns: result.numRuns, seed: result.seed, path: result.counterexamplePath, numShrinks: result.numShrinks }, null, 2));
    if (result.failed !== !safe) throw new Error('Unexpected scheduler control result');
  }
  console.log('Scheduler controls passed');
}
main().catch(e => { console.error(e); process.exitCode = 1; });
