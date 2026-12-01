import * as fc from 'fast-check';
import * as assert from 'node:assert/strict';
import { arbitraryForType } from '../../task3/generate_inputs';
const cases: [string, (v: unknown) => boolean][] = [
    ['string', v => typeof v === 'string'],
    ['number', v => typeof v === 'number' && Number.isFinite(v)],
    ['boolean', v => typeof v === 'boolean'],
    ['string | null', v => v === null || typeof v === 'string'],
    ['string | string[] | null', v => v === null || typeof v === 'string' || (Array.isArray(v) && v.every(x => typeof x === 'string'))],
];
for (const [type, predicate] of cases) {
    const arb = arbitraryForType(type);
    assert.ok(arb, type);
    fc.assert(fc.property(arb, predicate), {seed: 6710, numRuns: 100});
    console.log(type + ': Passed');
}
for (const type of ['any', 'vscode.ExtensionContext', 'CommentTag', '(x: string) => void']) {
    assert.equal(arbitraryForType(type), undefined);
    console.log(type + ': Unsupported (correctly rejected)');
}
