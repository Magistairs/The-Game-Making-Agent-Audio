# Process sheet

Each process has a sheet in `skills/<process>/sheet.md`, so that a project or an agent can
pick a process from facts. Every field is a `##` heading with its value below it. All fields
are required: a value that does not apply says so (for example "none"). HTML comments do not
count as a value. Skills that produce no audio (`audio` and `setup`) are not processes and have no sheet.

| Field | What it states |
|---|---|
| Run mode | `unattended`, or `human step` and which step |
| Cost and API keys | what running it costs and which API keys it needs |
| Output licence | the licence of the audio it produces, and where that licence comes from |
| Styles covered | the styles or kinds of sound it can produce |
| Output check | how the output is checked |

## Template

```markdown
# <process>

## Run mode

## Cost and API keys

## Output licence

## Styles covered

## Output check
```
