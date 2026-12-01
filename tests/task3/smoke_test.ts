import * as fc from "fast-check";

function add(a: number, b: number): number {
    return a + b;
}

const result = fc.check(
    fc.property(
        fc.integer({ min: -100000, max: 100000 }),
        fc.integer({ min: -100000, max: 100000 }),
        (a, b) => {
            return add(a, b) === add(b, a);
        }
    ),
    {
        numRuns: 100,
        seed: 6710
    }
);

console.log("COMP 6710 - Property-Based Testing");
console.log("Function: add");
console.log("Property: Commutativity");
console.log("Seed:", result.seed);
console.log("Test runs:", result.numRuns);
console.log("Status:", result.failed ? "Failed" : "Passed");

if (result.failed) {
    console.log("Counterexample:", result.counterexample);
    process.exitCode = 1;
}
