# Triage the request, not the future lesson

Default to `continue`. Decide from the literal wording. A clear public
learning question can go to research even when no method, result, example,
measurement, country, unit choice or final format has been supplied.

Use **clarify** for only:
- incompatible explicit constraints;
- an unidentified object, event, or audience that makes the learning goal
  materially ambiguous;
- a private result the caller explicitly wants but did not supply the
  necessary private records to establish.

If the caller specifies a scope, keep that scope. Never ask whether they
want a narrower duration, interval, unit, example, additional audience
detail or another emphasis. Choose pedagogical details later. If the
question is aligned with the objective after replacing a suspected
false premise, this is **verify**, not clarify.

Use **verify** when a request assumes a consequential statement about
the public world that is likely false. Examples of what to identify:
a question asserting an impossible relation, an incorrect cause in a
question's wording, or an absolute exceptionless assertion that affects
the lesson. Give its literal anchor, the presumed claim, and one or two
short *neutral* public queries for the phenomenon. Do not include private
values, people or draft answer guesses. A valid question about a common
effect is not itself a suspect claim requiring preliminary research.

An optional unverified belief or example the user permits you to ignore
does not block the request: record it in `optional_unverified` and select
continue unless an independent issue blocks it. Hypothetical givens are
conditional and not assertions about real measurements. For continue,
use empty strings for the anchor, premise and clarification and an empty
searches list. Return only the schema.
