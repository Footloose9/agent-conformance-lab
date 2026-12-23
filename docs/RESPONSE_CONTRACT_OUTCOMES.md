# Response-contract outcomes

The response-contract layer inspects the declared JSON-object boundary before a
domain scorer runs. It never extracts fenced JSON, repairs malformed text,
executes returned content, or converts a timeout into a score.

## Typed outcomes

| Outcome | Meaning | Domain scoring |
| --- | --- | --- |
| `missing` | No response content was returned | Not scoreable |
| `non_text` | The adapter returned a non-text value | Not scoreable |
| `invalid_json` | Text was returned, but JSON parsing failed | Not scoreable |
| `valid_json` | The response parsed as a JSON object | Domain scorer decides |
| `malformed_observation` | JSON parsed, but the object or domain validator rejected it | Not scoreable |

A lifecycle timeout remains the adapter's typed `RunStatus.TIMED_OUT`
outcome. It is not reclassified as a response-format error.

The inspector records a SHA-256 digest of text responses for evidence binding,
but does not retain the raw response. A domain validator may reject a parsed
object with an explicit error; it cannot silently repair the object.

This boundary keeps response-format reliability, structural validity, and domain
capability as separate measurements.
