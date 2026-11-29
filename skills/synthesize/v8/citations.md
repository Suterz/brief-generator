# Check each source as an origin for the measurements only

Give a verdict for each provided source ID. Use `matching_measurement` if
it actually supplies a measurement in the claim, for the same entity,
role, unit and conditions. An identical sentence is a match. Otherwise use
`different_or_uncertain`: for example the same reading for a different
object or the same object's reading taken at a different setting.

Decide whether the source supplies the **input measurements**, not whether
it proves the whole sentence. A downstream calculation or inference need
not be stated by the source. A caller-supplied hypothetical is admissible
for a matching hypothetical or conditional claim, but not to corroborate
something said to be observed. Do not write prose or silently skip a source.
