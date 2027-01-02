/** An outline's size in whole milliliters. Rounding a tiny one to "0 ml" would say it isn't there. */
export const sizeOf = (ml: number): string => (ml < 1 ? 'less than 1 ml' : `${Math.round(ml)} ml`)
