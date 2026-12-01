import * as fc from 'fast-check';

export interface Parameter {
    name: string;
    type: string;
    optional: boolean;
    rest: boolean;
}

// Conservative subset: reject types whose constraints are unknown.
export function arbitraryForType(raw: string): fc.Arbitrary<unknown> | undefined {
    const type = raw.trim();
    switch (type) {
        case 'string': return fc.string({maxLength: 100});
        case 'number': return fc.double({noNaN: true, noDefaultInfinity: true});
        case 'boolean': return fc.boolean();
        case 'bigint': return fc.bigInt();
        case 'null': return fc.constant(null);
        case 'undefined': return fc.constant(undefined);
        case 'true': return fc.constant(true);
        case 'false': return fc.constant(false);
    }
    if (/^-?\d+(?:\.\d+)?$/.test(type)) return fc.constant(Number(type));
    if (/^"[^"\\]*"$/.test(type) || /^'[^'\\]*'$/.test(type)) return fc.constant(type.slice(1,-1));
    // Only split simple unions, not nested generics or function signatures.
    if (type.includes('|') && !/[<>(){}"']/.test(type)) {
        const parts = type.split('|').map(arbitraryForType);
        if (parts.every((p): p is fc.Arbitrary<unknown> => p !== undefined)) return fc.oneof(...parts);
        return undefined;
    }
    const array = /^(?:readonly\s+)?(string|number|boolean|bigint)\[\]$/.exec(type) ?? /^(?:ReadonlyArray|Array)<(string|number|boolean|bigint)>$/.exec(type);
    if (array) {
        const item = arbitraryForType(array[1]);
        if (item) return fc.array(item, {maxLength: 20});
    }
    return undefined;
}

export function arbitraryForParameter(p: Parameter): fc.Arbitrary<unknown> | undefined {
    if (p.rest) return undefined;
    const arb = arbitraryForType(p.type);
    return arb && p.optional ? fc.option(arb, {nil: undefined}) : arb;
}
