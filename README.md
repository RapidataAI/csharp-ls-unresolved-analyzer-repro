# csharp-ls: `textDocument/implementation` fails when an analyzer reference is unresolved

If any project in a solution has an analyzer reference Roslyn cannot resolve,
`textDocument/implementation` returns `-32603 Internal error: AggregateException`
for **every** symbol in the solution.

The inner exception comes from Roslyn:

```
System.InvalidOperationException: Unexpected value
  'Microsoft.CodeAnalysis.Diagnostics.UnresolvedAnalyzerReference'
  of type 'Microsoft.CodeAnalysis.Diagnostics.UnresolvedAnalyzerReference'
  at Microsoft.CodeAnalysis.Serialization.SerializerService.CreateChecksum(AnalyzerReference reference)
  at Microsoft.CodeAnalysis.Serialization.ChecksumCache.GetOrCreateChecksumCollection(...)
```

`SerializerService.CreateChecksum` has no case for `UnresolvedAnalyzerReference` and
throws. `textDocument/implementation` reaches that path through the out-of-process
symbol finder, which checksums the solution. `textDocument/definition` does not, so it
keeps working — which makes this easy to misread as a problem with the queried symbol.

## Reproducing

```bash
dotnet tool install csharp-ls --version 0.24.0 --tool-path ./tools
./repro.sh ./tools/csharp-ls
```

```
=== A: restore only — analyzer reference is UNRESOLVED ===
ERROR  {"code": -32603, "message": "Internal error: AggregateException"}
    UnresolvedAnalyzerReference in server stderr: 2

=== B: after build — analyzer reference RESOLVES ===
OK     1 implementation(s)
```

The only variable is whether `MyGenerator` has been built.

## What the repro contains

Ten lines of C# in two projects.

`src/MyApp/MyApp.csproj` references the other project as an analyzer:

```xml
<ProjectReference Include="../MyGenerator/MyGenerator.csproj"
                  OutputItemType="Analyzer"
                  ReferenceOutputAssembly="false" />
```

An analyzer `ProjectReference` resolves to the referenced project's **output assembly**.
`dotnet restore` never produces one — only a build does. Until then Roslyn substitutes an
`UnresolvedAnalyzerReference`, and any request that checksums the solution throws.

`MyGenerator` is an empty class library. It does not need to contain a source generator,
reference `Microsoft.CodeAnalysis`, or compile to anything in particular — the reference
only has to be unresolved.

The queried symbol is irrelevant. `IGreeter.Greet` is a one-line interface method with a
single implementation in the same project:

```csharp
public interface IGreeter
{
    string Greet(string name);
}
```

## Expected behaviour

An unresolved analyzer should not make symbol queries fail. Skipping it when computing
checksums, or checksumming it by identity, leaves `textDocument/implementation` working.
Analyzers do not affect what implements what.

## Impact on tooling

Any tool that runs `dotnet restore` and then queries csharp-ls, without building first,
gets `-32603` for every implementation query in a repository that references source
generators or analyzers via `ProjectReference`. Because the failure is in solution-wide
checksum computation rather than in the queried project, one unbuilt analyzer project
breaks queries everywhere in the solution.

## Environment

- .NET SDK 10.0.400
- csharp-ls 0.24.0
- Python 3.8+ for `probe.py` (standard library only)
