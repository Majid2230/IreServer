# A boss label in two assemblies

This example changes the caption for a fictional encounter while leaving its rating and a second encounter untouched. It uses only the source files in this directory, Python 3.11+, Mono (`mcs` and `mono`) and Mono.Cecil 0.11.5.

From the repository root on the `ire_slop` branch, run

```sh
python3 standalone/reference/example/run.py
```

[The runner](run.py) uses the verified copy of Mono.Cecil in `standalone/managed/` if available. Otherwise it fetches the pinned package from NuGet and checks both the package and DLL hashes. It builds in a temporary directory and checks these results.

```text
Card.exe
  Boss120 (rating 120)
  Boss80 (rating 80)
LinkedCard.exe
  Lv100 / Boss120 (rating 120)
  Boss80 (rating 80)
PASS
```

## What changed

[Card.cs](Card.cs) builds a string from an integer. [Labels.cs](Labels.cs) contains a separate formatting rule. [Link.cs](Link.cs) uses Mono.Cecil to import that rule into the sample executable and add two intermediate language (IL) instructions just before the caption returns.

| Instruction | Values on the evaluation stack after the step |
| --- | --- |
| Original caption calculation | `"Boss120"` |
| `ldarg.0` loads the rating | `"Boss120"`, `120` |
| `call Labels.Decorate` consumes both arguments and returns a string | `"Lv100 / Boss120"` |
| `ret` returns the new caption to the caller | Empty |

The sample assumes a single straight-line return. The [real UI code](../../overlay/tools/Patch.cs#L283-L312) checks two separate label layouts and preserves the shared quest data. [Back to the client walkthrough](../README.md)
