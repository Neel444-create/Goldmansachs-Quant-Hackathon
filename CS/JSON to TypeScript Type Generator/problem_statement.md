# JSON to TypeScript Type Generator

Goldman Sachs India Hackathon 2026 - CS, Problem 3

Given a JSON array of objects on stdin, output deterministic TypeScript `.d.ts` declarations.

## Input Format

```text
T
RootTypeName
compact JSON array
...
```

For each of `T` test cases:

- One line contains the root type name.
- One line contains a valid compact JSON array of objects.

## Output Format

- Print one declaration block per test case.
- Separate consecutive blocks with a line containing exactly `---`.
- End output with exactly one trailing newline.

## Key Rules

- Interfaces use `export interface Name {`.
- Empty interfaces are emitted as `export interface Name {}`.
- Properties are sorted by ASCII key order.
- Optional fields use `?` when absent from at least one object at that interface path.
- Primitive types are `string`, `number`, `boolean`, and `null`.
- Union components are sorted by ASCII representation.
- Arrays use `<type>[]`; union element arrays use `(<union>)[]`.
- Empty arrays with no observed elements become `unknown[]`.
- Nested object interfaces are named from the immediate parent key by capitalizing only the first character.
- Each unique path creates its own interface, even if shapes match.
- Name collisions are resolved with suffixes `2`, `3`, etc. after reserving the root name.
