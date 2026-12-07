/**
 * Test-only type shims for the two Node built-ins used by node:test files.
 * G2 tooling approval was not granted, so @types/node is not installed.
 * Remove this file if @types/node is added later.
 */
declare module 'node:test' {
  export function test(name: string, fn: () => void | Promise<void>): void;
}

declare module 'node:assert/strict' {
  interface AssertStrict {
    (value: unknown, message?: string): asserts value;
    equal(actual: unknown, expected: unknown, message?: string): void;
    deepEqual(actual: unknown, expected: unknown, message?: string): void;
    match(value: string, regexp: RegExp, message?: string): void;
    doesNotMatch(value: string, regexp: RegExp, message?: string): void;
    ok(value: unknown, message?: string): asserts value;
    rejects(
      block: (() => Promise<unknown>) | Promise<unknown>,
      error?: RegExp | ((error: unknown) => boolean),
      message?: string,
    ): Promise<void>;
  }

  const assert: AssertStrict;
  export default assert;
}
