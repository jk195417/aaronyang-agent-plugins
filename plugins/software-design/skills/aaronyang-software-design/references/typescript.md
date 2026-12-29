# TypeScript

How the general checks apply in TypeScript. An existing repository's own conventions win.

## Types

- Means here: the compiler proves a value's shape; nobody asserts it.
- Check: does any `as` or `!` claim something the compiler could not verify?
- Signs: `as SomeType` on parsed JSON or an API response; `!` to silence a null check; `any` in a signature.
- Do: parse unknown data at the boundary (a schema or a parser function returning the domain type), narrow with type guards inside, and constrain generics instead of casting. `as const` is fine.

Annotate exported functions and module boundaries; let inference handle locals.

## Compiler settings

Turn on `strict`, `noUncheckedIndexedAccess`, `noImplicitReturns` and `noFallthroughCasesInSwitch` in a new project. In an existing one, enable them one at a time.

## Shape of the code

- Keep data and pure logic in files without UI imports, so they are testable alone.
- Return early instead of nesting; prefer declarative transforms, but avoid accidental quadratic work (a `find` inside a `map`: build a `Map` first).
- Inject dependencies through parameters (or React Context for UI); no DI container.
